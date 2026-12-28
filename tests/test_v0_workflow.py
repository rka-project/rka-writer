"""Offline, local regression cases for the revision state machine."""

import os
import shutil
from copy import deepcopy
from pathlib import Path

import pytest

from rka_writer import workflow as w
from rka_writer.io_utils import dump, manifest, read_json
from rka_writer.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "docs/contracts/revision-handoff-v1/example"
SUITE = Path(os.environ.get("RKA_SUITE_ROOT", ROOT.parent / "fu-research-suite"))
REVIEWER = Path(
    os.environ.get("RKA_REVIEWER_ROOT", ROOT.parent.parent / "academic-reviewer")
)


@pytest.fixture
def paper(tmp_path):
    ws = Workspace.create(tmp_path / "private", "lab", "paper")
    shutil.copytree(EXAMPLE / "packet", ws.path / "packet", dirs_exist_ok=True)
    return ws


def opened(s):
    return s.emit(
        "request", "r1", [], read_json(EXAMPLE / "revision-events.json")[0]["payload"]
    )


def prepare(ws):
    ws.freeze(ws.path / "packet", "first", "git:a")
    with ws.transaction() as s:
        opened(s)
        w.admission(s, "admitted", ["r1"], ["comparison-1"])


def preview(ws, plan=None):
    if not SUITE.exists():
        pytest.skip("Set RKA_SUITE_ROOT to exercise the real Suite")
    prepare(ws)
    with ws.transaction() as s:
        return w.preview(
            s, "p", "admitted", plan or read_json(EXAMPLE / "revision.json"), SUITE
        )


def decision(s, preview_id="p", outcome="accept"):
    data = w.decision_scope(s, ["r1"], preview_id, SUITE)["scope"]
    data.update(
        id="author-2",
        outcome=outcome,
        reason="Compared the claim and wording.",
        meaning_checked=True,
        finding_actions=[],
    )
    return {"actor": "fixture-author", "decisions": [data]}


def test_failed_initialization_does_not_replace_an_existing_workspace(paper):
    with pytest.raises(FileExistsError):
        Workspace.create(paper.path, "not-lab", "new")
    assert read_json(paper.path / "writer.json")["project_id"] == "lab"
    with pytest.raises(ValueError):
        paper.freeze(paper.path, "oops", "local:1")
    with pytest.raises(ValueError):
        paper.freeze(paper.path / "packet", "../bad", "local:1")
    assert read_json(paper.path / "ledger.json")["rounds"] == []


def test_no_change_needs_an_exact_decision_but_no_suite_or_reader(paper):
    paper.freeze(paper.path / "packet", "first", "git:a")
    with paper.transaction() as s:
        opened(s)
        choice = decision(s, None, "no_change")
        bad = deepcopy(choice)
        bad["decisions"][0]["base_revision"] = "other"
        with pytest.raises(ValueError, match="another base"):
            w.decide(s, "wrong", bad, SUITE)
        event = w.decide(s, "settled", choice, SUITE)
        assert event["parents"] == ["r1"]
        assert not (s.root / "preview").exists()
    with paper.transaction() as s:
        assert w.decide(s, "settled", choice, SUITE) == event
        assert len(s.events) == 2
        with pytest.raises(ValueError, match="already decided"):
            w.admission(s, "new", ["r1"], ["comparison-1"])


def test_replay_new_generation_and_corrupt_frozen_inputs(paper):
    prepare(paper)
    with paper.transaction() as s:
        assert opened(s) == s.events[0]
        changed = deepcopy(s.events[0])
        changed["payload"]["summary"] = "Changed"
        with pytest.raises(ValueError, match="collision"):
            s.append(changed)
        (s.root / "packet" / "extra").write_text("late")
    with pytest.raises(ValueError, match="frozen packet changed"), paper.transaction():
        pass
    with pytest.raises(ValueError, match="stale round"):
        paper.freeze(paper.path / "packet", "next", "git:b")
    with pytest.raises(ValueError, match="frozen packet changed"):
        paper.freeze(paper.path / "packet", "next", "git:b", previous="first")


def test_rules_and_manual_edits_invalidate_only_affected_bindings(paper):
    prepare(paper)
    path = paper.path / "packet/main.tex"
    path.write_text(path.read_text().replace("measure latency", "study latency"))
    human = path.read_bytes()
    with paper.transaction() as s:
        delta = w.changes(s)
        assert delta["impacted"] == ["comparison-1"]
        assert "study latency" in delta["manual_edits"][0]["after"]
        with pytest.raises(ValueError, match="stale"):
            w.preview(s, "p", "admitted", {}, SUITE)
    assert path.read_bytes() == human
    paper.freeze(paper.path / "packet", "next", "git:b", previous="first")
    (paper.path / "CURRENT.md").write_text("Change the question.")
    with paper.transaction() as s:
        assert w.changes(s)["rules_changed"]
        with pytest.raises(ValueError, match="stale"):
            s.current()


def test_unresolved_scope_and_debt_are_not_silently_ignored(paper):
    paper.freeze(paper.path / "packet", "first", "local:1")
    with paper.transaction() as s:
        old = opened(s)
        conflict = dict(
            old["payload"],
            request_id="q2",
            topic="other",
            category="D",
            sources=[{"channel": "mail", "locator": "later:1"}],
        )
        s.emit("request", "conflict", [], conflict)
        with pytest.raises(ValueError, match="intersecting"):
            w.admission(s, "a", ["r1"], ["comparison-1"])
        w.admission(
            s, "a", ["r1"], ["comparison-1"], {"conflict": "Independent target"}
        )
        s.debt("Check manual edit", ["comparison-1"])
        with pytest.raises(ValueError, match="debt"):
            w.preview(s, "p", "a", {}, SUITE)
    paper.freeze(paper.path / "packet", "next", "git:b", previous="first")
    with paper.transaction() as s:
        assert (
            w.reconcile(
                s, "fixture-author", "Checked the recorded scope", ["comparison-1"]
            )[0]["cleared_in"]
            == "next"
        )
        with pytest.raises(ValueError, match="current request"):
            w.admission(s, "b", ["r1"], ["comparison-1"])


def test_planned_result_cannot_be_accepted_even_if_numeric_lint_passes(paper):
    plan = read_json(EXAMPLE / "revision.json")
    plan["targets"][0]["edits"][0]["new"] = (
        "We verified the latency of both methods in one lab."
    )
    preview(paper, plan)
    with paper.transaction() as s:
        report = w.inspect_candidate(s, "p", SUITE)
        assert not report["raw_blocking"]
        assert "planned_force" in {i["code"] for i in report["issues"]}
        with pytest.raises(ValueError, match="blocked"):
            w.decide(s, "accept", decision(s), SUITE)
        assert (
            w.decide(s, "reject", decision(s, outcome="reject"), SUITE)["payload"][
                "outcome"
            ]
            == "reject"
        )


def test_reading_comparison_replays_the_exact_preview_without_an_event(paper):
    preview(paper)
    before = manifest(paper.path)
    with paper.transaction() as s:
        checked = w.inspect_candidate(s, "p", SUITE, reading_round="first")
        report = checked["reading_comparison"]
        assert not report["unavailable"]
        assert report["base_to_target"] == report["reading_to_target"]
        candidate = s.root / "preview/candidate/main.tex"
        assert report["target_source_sha256"] == manifest(candidate.parent)["main.tex"]
        assert checked["candidate_sha256"] != report["target_source_sha256"]
        assert "reading_comparison" not in w.decision_scope(s, None, "p", SUITE)
    assert manifest(paper.path) == before
    candidate.write_bytes(candidate.read_bytes() + b"\n")
    with paper.transaction() as s, pytest.raises(ValueError, match="differ"):
        w.inspect_candidate(s, "p", SUITE, reading_round="first")


def test_fresh_review_invalidates_decision_and_requires_finding_action(paper):
    if not REVIEWER.exists():
        pytest.skip("Set RKA_REVIEWER_ROOT to exercise the independent reader index")
    before = manifest(paper.path / "packet")
    preview(paper)
    with paper.transaction() as s:
        old = decision(s)
        info = w.export_reader(s, "p", SUITE, REVIEWER)
        assert not any(
            b"writer-intent" in p.read_bytes() for p in (s.root / "blind").iterdir()
        )
        report = dict(
            info,
            reader="independent",
            run_id="run1",
            coverage="First sentence",
            stop="stop",
            verdict="not_assessed",
            findings=[
                {"candidate_id": "f1", "block_id": "B0001", "quote": "in one lab"}
            ],
        )
        with pytest.raises(ValueError, match="edition"):
            w.review(
                s, "wrong", "p", dict(report, snapshot_sha256="0" * 64), SUITE, REVIEWER
            )
        w.review(s, "rev", "p", report, SUITE, REVIEWER)
        with pytest.raises(ValueError, match="another base"):
            w.decide(s, "bad", old, SUITE)
        d = decision(s)
        with pytest.raises(ValueError, match="every finding"):
            w.decide(s, "bad", d, SUITE)
        d["decisions"][0]["finding_actions"] = [
            {
                "review_id": "rev",
                "candidate_id": "f1",
                "action": "declined",
                "reason": "The one-lab boundary matters.",
            }
        ]
        assert w.decide(s, "done", d, SUITE)["parents"] == ["p", "rev"]
    assert manifest(paper.path / "packet") == before


def test_later_request_or_preview_bytes_block_prior_approval(paper):
    preview(paper)
    with paper.transaction() as s:
        choice = decision(s)
        item = s.events[0]["payload"]
        s.emit(
            "request",
            "r2",
            [],
            dict(item, event="clarified", previous="r1", reason="Clarification"),
        )
        with pytest.raises(ValueError, match="request changed"):
            w.decide(s, "bad", choice, SUITE)


def test_changed_evidence_survives_freeze_as_reconciliation_debt(paper):
    prepare(paper)
    packet = paper.path / "packet"
    (packet / "basis.md").write_text("The original evidence needs review.")
    with paper.transaction() as s:
        assert w.changes(s)["impacted"] == ["comparison-1"]
    paper.freeze(packet, "second", "local:2", previous="first")
    with paper.transaction() as s:
        s.emit(
            "request",
            "new",
            [],
            dict(s.events[0]["payload"], previous="r1", event="clarified"),
        )
        with pytest.raises(ValueError, match="debt"):
            w.admission(s, "fresh", ["new"], ["comparison-1"])
        assert w.reconcile(
            s,
            "fixture-author",
            "Reviewed the scope with new evidence.",
            ["comparison-1"],
        )
        w.admission(s, "fresh", ["new"], ["comparison-1"])


@pytest.mark.skipif(
    not REVIEWER.exists() or not SUITE.exists(),
    reason="needs sibling review and preview tools",
)
def test_split_inherits_approved_meaning_but_not_author_acceptance(paper):
    packet = paper.path / "packet"
    record = read_json(packet / "record.json")
    old = record["intents"][0]
    old["status"] = "retired"
    children = [
        dict(
            old,
            intent_id="left",
            text="Compare the methods.",
            term_lock_ids=[],
            status="approved",
        ),
        dict(
            old,
            intent_id="right",
            text="Measure latency in one lab.",
            status="approved",
        ),
    ]
    record["intents"].extend(children)
    remap = {
        "operation": "split-from",
        "retired": [w.intent(old)],
        "retained_as": list(map(w.intent, children)),
        "meaning": "asserted_preserved",
    }
    record["remaps"] = [remap]
    (packet / "record.json").write_bytes(dump(record))
    paper.freeze(packet, "first", "local:1")
    plan = read_json(EXAMPLE / "revision.json")
    source = (packet / "main.tex").read_text().splitlines()
    edit = plan["targets"][0]["edits"][0]
    edit.update(
        old="\n".join(source[2:4]),
        new=(
            "% writer-intent: left@1 | Compare the methods.\nWe plan to compare both methods.\n"
            "% writer-intent: right@1 | Measure latency in one lab.\nWe will measure latency in one lab."
        ),
    )
    with paper.transaction() as s:
        opened(s)
        w.admission(s, "a", ["r1"], ["left", "right"])
        w.preview(s, "p", "a", plan, SUITE)
        view = w.decision_scope(s, None, "p", SUITE)
        assert not view["issues"] and len(view["remap_report"][0]["retained_as"]) == 2
        comparison = w.inspect_candidate(s, "p", SUITE, reading_round="first")
        (group,) = comparison["reading_comparison"]["reading_to_target"]
        assert [r["intent_id"] for r in group["before"]] == ["comparison-1"]
        assert [r["intent_id"] for r in group["after"]] == ["left", "right"]
        with pytest.raises(ValueError, match="independent audit"):
            w.decide(s, "bad", decision(s), SUITE)
        info = w.export_reader(s, "p", SUITE, REVIEWER)
        report = dict(
            info,
            reader="second-reader",
            audited_remaps=[remap],
            run_id="run-1",
            verdict="preserved",
            stop="undetermined",
            coverage="Compared both sides",
            findings=[],
        )
        with pytest.raises(ValueError, match="edition"):
            w.review(
                s,
                "stale",
                "p",
                dict(report, admission_sha256="0" * 64),
                SUITE,
                REVIEWER,
            )
        w.review(s, "review", "p", report, SUITE, REVIEWER)
        d = decision(s)
        d["decisions"][0]["editor"] = "second-reader"
        with pytest.raises(ValueError, match="independent audit"):
            w.decide(s, "self", d, SUITE)
        d["decisions"][0]["editor"] = "editor"
        assert w.decide(s, "accept", d, SUITE)["payload"]["outcome"] == "accept"


def test_duplicate_json_keys_rejected_before_event_import(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"outcome":"reject","outcome":"accept"}')
    with pytest.raises(ValueError, match="duplicate JSON"):
        read_json(bad)


def test_blank_form_cannot_approve_and_delivery_rechecks_later_holds(paper):
    preview(paper)
    with paper.transaction() as s:
        view = w.decision_scope(s, [], "p", SUITE)
        assert "one lab" in view["diff"]
        form = w.decision_form(view)
        assert form["decisions"][0]["outcome"] is None
        with pytest.raises(ValueError, match="attributed"):
            w.decide(s, "empty", form, SUITE)
        w.decide(s, "accepted", decision(s), SUITE)
        w.check_delivery_scope(s, "p")
        conflict = dict(
            s.events[0]["payload"],
            request_id="conflict",
            category="C",
            sources=[{"channel": "mail", "locator": "later:9"}],
        )
        s.emit("request", "late", [], conflict)
        with pytest.raises(ValueError, match="unresolved issue"):
            w.check_delivery_scope(s, "p")


def test_edited_ledger_cannot_mask_a_reviewer_verdict(paper):
    if not REVIEWER.is_dir():
        pytest.skip("requires local reviewer")
    preview(paper)
    with paper.transaction() as s:
        info = w.export_reader(s, "p", SUITE, REVIEWER)
        report = dict(
            info,
            reader="fixture",
            run_id="reader",
            coverage="Candidate",
            stop="continue",
            verdict="changed",
            findings=[],
        )
        w.review(s, "review", "p", report, SUITE, REVIEWER)
        with pytest.raises(ValueError, match="uncertain meaning"):
            w.decide(s, "bad", decision(s), SUITE)
        s.by_id["review"]["payload"]["verdict"] = "preserved"
        with pytest.raises(ValueError, match="conflicting review"):
            w.decision_scope(s, None, "p", SUITE)


def test_native_plan_protects_context_for_identical_sentence_text(paper):
    packet = paper.path / "packet"
    record = read_json(packet / "record.json")
    source = packet / "main.tex"
    lines = source.read_text().splitlines()
    second = lines[2].replace("comparison-1", "other")
    source.write_text("\n".join(lines[:4] + [second, lines[3], lines[4]]) + "\n")
    record["intents"].append(
        dict(record["intents"][0], intent_id="other", status="proposed")
    )
    (packet / "record.json").write_bytes(dump(record))
    prepare(paper)
    with paper.transaction() as s:
        admitted = s.by_id["admitted"]
        replacement = "We plan to measure latency for both methods in one lab."
        with pytest.raises(ValueError, match="one replacement"):
            w.native_plan(s, admitted, {"other": replacement})
        plan = w.native_plan(s, admitted, {"comparison-1": replacement})
        edit = plan["targets"][0]["edits"][0]
        assert edit["old"] == lines[2] + "\n" + lines[3]
        assert edit["new"] == lines[2] + "\n" + replacement
        assert (
            admitted["payload"]["bindings"][0]["editable_start"]
            == len(lines[2].encode()) + 1
        )
