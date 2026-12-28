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


def test_shared_range_unit_binds_both_endpoints_and_preserves_their_order():
    quantities = [
        {"value": v, "unit": "ms", "locator": "Table A"} for v in ("2.5", "8.0")
    ]
    rec = record(intent("a", quantities=quantities))
    for span in ("2.5 to 8.0 ms", "2.5 ms to 8.0 ms", "2.5–8.0 ms"):
        assert not check(line("a", f"Latency ranged from {span}."), rec)["issues"]
    for span in (
        "8.0 to 2.5 ms",
        "8.0 ms to 2.5 ms",
        "8.0 ms–2.5 ms",
        "2.5 to 8.1 ms",
        "2.5 to 8.0 s",
        "2.5 and 8.0 ms",
        "2.5 to 8.0 ms/s",
        "2.5 to 8.0 to 9 ms",
    ):
        assert "quantity_changed" in codes(
            check(line("a", f"Latency ranged from {span}."), rec)
        )
    quantities.pop()
    assert "number_unbound" in codes(
        check(line("a", "Latency ranged from 2.5 to 8.0 ms."), rec)
    )


def test_range_pairing_respects_repeated_values_and_independent_measurements():
    def times(*values):
        return record(
            intent(
                "a",
                quantities=[
                    {"value": v, "unit": "ms", "locator": "Table A"} for v in values
                ],
            )
        )

    rec = times("2", "8", "3", "9")
    valid = line("a", "The intervals were 2 to 8 ms and 3 ms to 9 ms.")
    assert not check(valid, rec)["issues"]
    for changed in (
        "The intervals were 2 ms to 9 ms and 3 ms to 8 ms.",
        "The intervals were 3 to 9 ms and 2 to 8 ms.",
    ):
        assert "quantity_changed" in codes(check(line("a", changed), rec))

    # A separate observation may precede a range with the same first value.
    repeated = times("2", "8", "2")
    text = line("a", "The delay was 2 ms with a range of 2 to 8 ms.")
    assert not check(text, repeated)["issues"]
    reversed_range = line("a", "The delay was 2 ms with a range of 8 ms to 2 ms.")
    assert "range_changed" in codes(check(reversed_range, repeated, baseline=text))
    # One occurrence may not satisfy both an upper and a lower endpoint.
    chain = line("a", "We report 2 ms to 8 ms to 9 ms and 8 ms.")
    assert "quantity_changed" in codes(check(chain, times("2", "8", "8", "9")))


def test_range_revisions_allow_unit_repetition_but_preserve_the_relation():
    rec = record(
        intent(
            "a",
            quantities=[
                {"value": v, "unit": "ms", "locator": "Table A"} for v in ("2", "8")
            ],
        )
    )
    span = line("a", "Latency ranged from 2 to 8 ms.")
    for same in ("Latency spanned 2–8 ms.", "Latency ranged from 2 ms to 8 ms."):
        assert not check(line("a", same), rec, baseline=span)["issues"]
    independent = line("a", "We recorded 2 ms and 8 ms.")
    for old, new in ((span, independent), (independent, span)):
        result = check(new, rec, baseline=old)
        assert codes(result) == {"range_changed"}
        assert result["impacted"] == ["a"]
    reordered = line("a", "We recorded 8 ms and 2 ms.")
    assert not check(reordered, rec, baseline=independent)["issues"]


def test_shared_unit_still_checks_each_comparator_and_source():
    low = {"value": "-1.5", "unit": "%", "locator": "A", "comparator": "about"}
    high = {"value": "+4", "unit": "%", "locator": "B"}
    rec = record(intent("a", quantities=[low, high]))
    text = line("a", "Changes ranged from about -1.5 to +4%.")
    assert not check(text, rec)["issues"]
    assert "quantity_changed" in codes(check(text.replace("about ", ""), rec))
    del high["locator"]
    assert "quantity_locator" in codes(check(text, rec))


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


def test_condition_capitalization_only_when_moved_to_the_opening():
    claim = {"actor": "team", "object": "cards", "condition": "after the first visit"}
    rec = record(intent("a", claim_ids=["count"]), claims={"count": claim})
    start = line("a", "The team counted cards after the first visit.")
    variant = line("a", "After the first visit, the team counted cards.")
    report = check(variant, rec, baseline=start)
    assert not report["issues"] and report["impacted"] == ["a"]
    for text in (
        variant.replace("visit,", "visits,"),
        variant.replace("After", "In April, After"),
        variant.replace("the first", "the First"),
        variant.replace("cards", "Cards"),
    ):
        assert "claim_changed" in codes(check(text, rec, baseline=start))
    rec["locked_spans"] = ["after the first visit"]
    assert codes(check(variant, rec, baseline=start)) == {"locked_span"}
    rec.pop("locked_spans")
    rec["terms"] = {"phrase": {"label": "after the first visit"}}
    rec["intents"][0]["term_lock_ids"] = ["phrase"]
    assert codes(check(variant, rec, baseline=start)) == {"term_missing"}


@pytest.mark.parametrize(
    "prefix,suffix",
    [
        ("at least", "or more"),
        ("at most", "or fewer"),
        ("at most", "or less"),
        ("exactly", "exactly"),
    ],
)
def test_count_qualifier_on_either_side_of_the_number(prefix, suffix):
    q = {
        "value": "15",
        "unit": "visits",
        "locator": "Pilot, Table A",
        "comparator": prefix,
    }
    rec = record(intent("a", quantities=[q]))
    before = line("a", f"The team records {prefix} 15 visits.")
    after = line("a", f"The team records 15 visits {suffix}.")
    assert not check(after, rec, baseline=before)["issues"]
    assert not check(before, rec, baseline=after)["issues"]
    assert not check(line("a", f"{prefix.capitalize()} 15 visits were recorded."), rec)[
        "issues"
    ]
    assert "quantity_changed" in codes(
        check(line("a", f"We plan {prefix} 15 visits {suffix}."), rec)
    )
    assert "quantity_changed" in codes(
        check(line("a", "The team records 15 visits."), rec, baseline=after)
    )
    del q["comparator"]
    assert not check(after, rec)["issues"]
    assert "quantity_changed" in codes(
        check(line("a", "The team records 15 visits."), rec, baseline=after)
    )
    other = "or fewer" if suffix == "exactly" else "exactly"
    assert "quantity_changed" in codes(
        check(line("a", f"The team records 15 visits {other}."), rec, baseline=after)
    )


def test_review_prompt_for_swapped_roles_does_not_block_a_passive_paraphrase():
    claim = {"actor": "instructor", "object": "student", "condition": "selected"}
    rec = record(intent("a", claim_ids=["p"]), claims={"p": claim})
    before = line("a", "The instructor selected the student.")
    for text in (
        "The student selected the instructor.",
        "The student was selected by the instructor.",
    ):
        view = check(line("a", text), rec, baseline=before)
        assert view["reader_text"] == text + "\n" and not view["issues"]
        assert [x["code"] for x in view["review_prompts"]] == ["role_order"]
    assert not check(
        line("a", "The instructor selected the student yesterday."),
        rec,
        baseline=before,
    ).get("review_prompts")


def test_unlocked_work_status_gets_a_prompt_not_a_new_approval_rule():
    rec = record(intent("a"))
    before = line("a", "The team plans training for volunteer drivers.")
    reported = line("a", "The team completed training for volunteer drivers.")
    view = check(reported, rec, baseline=before)
    assert not view["issues"] and view["reader_text"]
    assert view["review_prompts"][0]["code"] == "work_status"
    assert not check(before, rec, baseline=before).get("review_prompts")
    rec["intents"][0]["force"] = "planned"
    assert "planned_force" in codes(check(reported, rec, baseline=before))


def test_context_link_preserves_a_dependency_without_imposing_a_wording_template():
    rec = record(
        intent("a", context_claim_ids=["week"]),
        claims={
            "week": {
                "statement": "Count visits by district.",
                "condition": "Pilot week.",
            }
        },
    )
    passage = line("a", "Which areas did the route reach?")
    assert not check(passage, rec)["issues"]
    later = deepcopy(rec)
    later["claims"]["week"]["condition"] = "School year."
    assert impact(rec, later) == ["a"]
    del later["claims"]["week"]
    assert "missing_dependency" in codes(check(passage, later))
