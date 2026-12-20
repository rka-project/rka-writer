"""Offline record and source invariants on fictional manuscripts."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from rka_writer.checks import check_document, impact

EXAMPLE = Path(__file__).parents[1] / "docs/contracts/revision-handoff-v1/example"


def intent(name, **kwargs):
    return {"intent_id": name, "version": 1, "text": f"Explain {name}.", **kwargs}


def record(*intents, **fields):
    return {
        "paragraph_id": "p1",
        "owner": "author",
        "purpose": "Compare methods.",
        "intents": list(intents),
        **fields,
    }


def line(name, prose):
    return f"<!-- writer-intent: {name}@1 | Explain {name}. -->\n{prose}\n"


def check(source, rec, **kwargs):
    return check_document(source, rec, filename="paper.md", **kwargs)


def codes(result):
    assert result["reader_text"] == ""
    return {f["code"] for f in result["issues"]}


def test_v1_reader_and_source_spans_are_distinct():
    rec = json.loads((EXAMPLE / "packet/record.json").read_bytes())
    old = (EXAMPLE / "packet/main.tex").read_text()
    new = (EXAMPLE / "candidate/main.tex").read_text()
    result = check_document(new, rec, filename="main.tex", baseline=old)
    assert not result["issues"]
    assert result["impacted"] == ["comparison-1"]
    assert result["reader_text"] == (EXAMPLE / "reader.txt").read_text()
    (row,) = result["sentences"]
    assert new.encode()[row["comment_start"] : row["start"]].startswith(
        b"% writer-intent:"
    )
    revised = new.replace("plan to compare", "verified")
    assert "planned_force" in codes(
        check_document(revised, rec, filename="main.tex", baseline=old)
    )


def test_markdown_unicode_crlf_and_private_comments():
    source = "<!-- private: unrelated -->\r\n" + line(
        "a", "数据由研究者审核。"
    ).replace("\n", "\r\n")
    source += line("b", "   Café timing varies.")
    rec = record(
        intent("a"),
        intent("b", paragraph_id="p2"),
        paragraphs={"p2": {"purpose": "Explain."}},
    )
    result = check(source, rec)
    assert result["reader_text"] == "数据由研究者审核。\n\nCafé timing varies.\n"
    for row in result["sentences"]:
        assert source.encode()[row["start"] : row["end"]].decode() == row["text"]
        assert row["comment_start"] < row["start"]


def test_reversing_a_negation_is_not_an_ordinary_same_intent_edit():
    baseline = line("a", "The result cannot generalize.")
    rec = record(intent("a"))
    assert "negation_changed" in codes(
        check(line("a", "The result can generalize."), rec, baseline=baseline)
    )
    assert not check(
        line("a", "The result doesn’t generalize."), rec, baseline=baseline
    )["issues"]


@pytest.mark.parametrize(
    "prose",
    [
        "Two. Sentences.",
        "第一句。第二句。",
        "A fragment",
        "One. <!-- internal -->",
        "Memo [^private].",
        "[ref]: private.",
        ":::{note} hidden.",
        "A [link](file).",
        "<script>hidden.</script>",
    ],
)
def test_ambiguous_reader_edition_is_withheld(prose):
    assert codes(check(line("a", prose), record(intent("a"))))


def test_tex_comments_and_escaped_percentage():
    source = "% private\n% writer-intent: a@1 | Keep the denominator.\nIt took 25\\%. % private\n"
    rec = record(
        intent("a", quantities=[{"value": "25", "unit": "%", "locator": "T2"}])
    )
    result = check_document(source, rec, filename="main.tex")
    assert result["reader_text"] == "It took 25%.\n"
    assert result["sentences"][0]["text"] == r"It took 25\%."
    for changed in (
        r"\input{hidden}.",
        r"\iffalse Private.\fi",
        r"A sentence. % writer-intent: q@1 | Secret",
    ):
        assert codes(
            check_document(
                source.replace(r"It took 25\%.", changed), rec, filename="main.tex"
            )
        )


def test_missing_duplicate_or_detached_comment():
    old = line("a", "One.") + line("b", "Two.")
    rec = record(intent("a"), intent("b"))
    lost = check(line("a", "One.") + "Two.\n", rec, baseline=old)
    assert {"intent_missing", "intent_absent", "intent_deleted"} <= codes(lost)
    assert lost["impacted"] == ["b"]
    assert "intent_duplicate" in codes(check(old.replace("b@1", "a@1"), rec))
    assert "intent_orphan" in codes(check(old.replace("One.", "\nOne."), rec))
    assert "annotation_changed" in codes(
        check(old.replace("Explain a", "Invert a"), rec, baseline=old)
    )


def test_bounded_claim_and_example_preserve_exact_literal_and_locator():
    source = line(
        "a", "The timer reported latency below 12 ms in the lab with a blue device."
    )
    rec = record(
        intent("a", claim_ids=["timer"], example_ids=["room"], term_lock_ids=["time"]),
        claims={
            "timer": {
                "actor": "The timer",
                "object": "latency",
                "condition": "in the lab",
                "quantities": [
                    {
                        "value": "12",
                        "unit": "ms",
                        "comparator": "below",
                        "locator": "T1",
                    }
                ],
            }
        },
        examples={
            "room": {"parameters": {"device": {"value": "blue", "locator": "Fig. 1"}}}
        },
        terms={
            "time": {
                "label": "response time",
                "variants": ["latency"],
                "forbidden": ["speed"],
            }
        },
    )
    assert not check(source, rec)["issues"]
    for old, new, expected in (
        ("timer", "observer", "claim_changed"),
        ("in the lab", "everywhere", "claim_changed"),
        ("below 12 ms", "12 ms", "quantity_changed"),
        ("12 ms", "12 s", "quantity_changed"),
        ("below", "above", "quantity_changed"),
        ("12", "120", "quantity_changed"),
        ("blue", "green", "example_changed"),
        ("latency", "speed", "term_missing"),
        ("latency", "latency or speed", "term_forbidden"),
        ("blue", "blue 2", "number_unbound"),
    ):
        assert expected in codes(check(source.replace(old, new), rec))
    del rec["claims"]["timer"]["quantities"][0]["locator"]
    assert "quantity_locator" in codes(check(source, rec))


def test_qualified_term_and_lock_cannot_move_to_a_different_intent():
    old = line("a", "Latency may vary.") + line("b", "Timing varies.")
    rec = record(
        intent("a"), intent("b"), locked_spans=[{"text": "may vary", "intent_id": "a"}]
    )
    assert not check(old, rec)["issues"]
    swap = line("a", "Latency varies.") + line("b", "Timing may vary.")
    assert "locked_span" in codes(check(swap, rec, baseline=old))
    rec["style"] = "Short.\nEven shorter."
    assert "style_length" in codes(check(old, rec))


@pytest.mark.parametrize("split", [True, False])
def test_lineage_is_bijective_across_groups(split):
    pair = line("a", "We compared.") + line("b", "We measured.")
    single = line("c", "We compared and measured.")
    old, new = (single, pair) if split else (pair, single)
    start, finish = ("c", "ab") if split else ("ab", "c")
    rec = record(
        *(intent(x, status="retired") for x in start), *(intent(x) for x in finish)
    )

    def refs(names):
        return [{"intent_id": x, "version": 1} for x in names]

    remap = {
        "operation": "split-from" if split else "merged-from",
        "retired": refs(start),
        "retained_as": refs(finish),
        "meaning": "asserted_preserved",
    }
    assert "remap_required" in codes(check(new, rec, baseline=old))
    ok = check(new, rec, baseline=old, remaps=[remap])
    assert ok["issues"] == [] and ok["impacted"] == ["a", "b", "c"]
    assert "remap_lineage" in codes(
        check(new, rec, baseline=old, remaps=[remap, remap])
    )
    remap["meaning"] = "undetermined"
    assert "remap_uncertain" in codes(check(new, rec, baseline=old, remaps=[remap]))
    remap["meaning"] = "changed"
    assert "remap_decision" in codes(check(new, rec, baseline=old, remaps=[remap]))
    remap["decision_id"] = "semantic-2"
    assert check(new, rec, baseline=old, remaps=[remap])["issues"] == []


def test_split_can_redistribute_but_cannot_lose_evidence_or_retire_a_lock():
    old = line("a", "We plan to compare timing and reliability.")
    new = line("b", "We will compare timing.") + line(
        "c", "We will compare reliability."
    )
    rec = record(
        intent(
            "a",
            status="retired",
            force="planned",
            evidence_use_ids=["timing", "reliability"],
        ),
        intent("b", force="planned", evidence_use_ids=["timing"]),
        intent("c", force="planned", evidence_use_ids=["reliability"]),
        evidence={
            "timing": {"locator": "T1", "scope": "planned"},
            "reliability": {"locator": "T2", "scope": "planned"},
        },
        remaps=[
            {
                "operation": "split-from",
                "retired": [{"intent_id": "a", "version": 1}],
                "retained_as": [{"intent_id": x, "version": 1} for x in "bc"],
                "meaning": "asserted_preserved",
            }
        ],
    )
    assert check(new, rec, baseline=old)["issues"] == []
    rec["intents"][2]["evidence_use_ids"] = []
    assert "remap_obligations" in codes(check(new, rec, baseline=old))
    rec["intents"][0]["locked_text"] = "We plan to compare timing and reliability."
    assert "locked_text" in codes(check(new, rec, baseline=old))


def test_local_impact_does_not_reopen_unrelated_work_or_change_a_record():
    old = record(
        intent("a", claim_ids=["c"]),
        intent("b", evidence_use_ids=["e"]),
        intent("c", term_lock_ids=["t"]),
        claims={"c": {"actor": "A"}},
        evidence={"e": {"scope": "site"}},
        terms={"t": {"label": "timing"}},
        style="Be concise.",
    )
    new = deepcopy(old)
    new["style"] = "Be brief."
    assert impact(old, new) == []
    new["claims"]["c"]["actor"] = "B"
    assert impact(old, new) == ["a"]
    new["evidence"]["e"]["scope"] = "city"
    assert impact(old, new) == ["a", "b"]
    del new["terms"]["t"]
    assert impact(old, new) == ["a", "b", "c"]
    assert old["claims"]["c"]["actor"] == "A"


def test_invalid_dependency_arrays_are_not_treated_as_empty():
    with pytest.raises(TypeError, match="list"):
        check(line("a", "A sentence."), record(intent("a", quantities=None)))
    with pytest.raises(ValueError, match="Duplicate"):
        check(line("a", "A sentence."), record(intent("a"), intent("a")))
