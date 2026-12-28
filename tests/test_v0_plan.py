"""A fictional paper from an empty outline through a scoped pivot."""

import shutil
from pathlib import Path

import pytest

from rka_writer import draft, plan, workflow
from rka_writer.checks import check_document
from rka_writer.io_utils import dump, manifest, read_json
from rka_writer.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "docs/examples/argument-map"
PAIRED = ROOT / "docs/contracts/revision-handoff-v1/example"
SENTENCES = {
    "define@1": "We measure reach by the share of districts served.",
    "compare@1": "In the pilot, Route A served more districts but fewer people than Route B.",
    "explain@1": "The districts along Route B have more residents.",
    "deduplicate@1": "The team checks for repeat entries before it counts visits.",
}
ALL = list(SENTENCES)


@pytest.fixture
def paper(tmp_path):
    ws = Workspace.create(tmp_path / "w", "study", "routes")
    shutil.copytree(EXAMPLE / "packet", ws.path / "packet", dirs_exist_ok=True)
    return ws


def snapshot(ws, current="a", previous=None, **opts):
    return ws.freeze(
        ws.path / "packet", current, "local:" + current, previous=previous, **opts
    )


def record(ws):
    return read_json(ws.path / "packet/record.json")


def save(ws, r):
    (ws.path / "packet/record.json").write_bytes(dump(r))


def authorize(s, refs=ALL, key="technical", outcome="freeze"):
    expected = plan.scope(s, refs)["scope_sha256"]
    return plan.decide(
        s,
        key,
        refs,
        expected,
        "Demo author",
        "Reviewed the selected evidence.",
        outcome,
    )


def wording(s, name, text=None, key=None):
    text = text or SENTENCES[name]
    view = draft.proposal(s, name, text)
    return draft.select(
        s,
        name,
        text,
        decision_id=key or "w-" + name,
        actor="Demo author",
        reason="Checked scope.",
        expected=view["scope_sha256"],
        meaning_checked=True,
    )


def route(s):
    s.emit("request", "suggestion", [], read_json(EXAMPLE / "request.json"))
    return plan.route(
        s, "suggestion", "science", ["claim:rank"], "The denominator could change."
    )


def test_begin_with_a_question_and_an_unplaced_paragraph(paper):
    r = record(paper)
    r["plan"]["outline"] = []
    r["intents"] = []
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        view = plan.overview(s)
        assert view["planning_only"]
        assert view["nodes"]["paragraph:metric"]["gaps"]
        assert view["nodes"]["claim:rank"]["depends_on"] == [
            "question",
            "source:districts",
        ]
        with pytest.raises(ValueError, match="no prose"):
            workflow.check(s)
        with pytest.raises(ValueError, match="unresolved"):
            draft.assemble(s)


@pytest.mark.parametrize(
    "invalid",
    [
        "cycle",
        "paragraph",
        "scope",
        "ambiguous",
        "unsafe",
        "duplicate",
        "style",
        "unknown",
    ],
)
def test_reject_bad_references_before_freezing(paper, invalid):
    r = record(paper)
    if invalid == "cycle":
        r["intents"][0]["requires_intents"] = ["compare@1"]
    if invalid == "paragraph":
        r["plan"]["outline"][1]["paragraphs"].append("metric")
    if invalid == "scope":
        r["plan"]["claim_sources"]["rank"] = ["missing"]
    if invalid == "ambiguous":
        (paper.path / "packet/main.md").write_text("Manual draft.")
    if invalid == "unsafe":
        r["exhibits"]["routes"]["path"] = "../secret"
    if invalid == "duplicate":
        r["intents"].append(dict(r["intents"][0], version=2))
    if invalid == "style":
        r["style"] = "Always\nNever"
    if invalid == "unknown":
        r["plan"]["outline"][1]["paragraphs"].append("missing")
    save(paper, r)
    with pytest.raises(ValueError):
        snapshot(paper)
    assert not (paper.path / "rounds/a").exists()


def test_technical_scope_is_exact_and_has_no_authority_over_other_branches(paper):
    (paper.path / "packet/visits.md").unlink()
    snapshot(paper)
    with paper.transaction() as s:
        assert plan.scope(s, ALL)["blockers"]
        with pytest.raises(ValueError, match="resolve"):
            authorize(s)
        a = authorize(s, ALL[:3])
        assert (
            plan.decide(
                s,
                a["id"],
                ALL[:3],
                a["scope_sha256"],
                a["actor"],
                a["reason"],
                "freeze",
            )
            == a
        )
        with pytest.raises(ValueError, match="collision"):
            plan.decide(
                s, a["id"], ALL, a["scope_sha256"], a["actor"], a["reason"], "freeze"
            )
        with pytest.raises(ValueError, match="missing"):
            plan.brief(s, ALL[-1])
        b = plan.brief(s, "compare@1")
        assert b["context_source_ids"] == ["districts"]
        assert b["paragraph"]["reader_question"].startswith("Why")
        assert b["transition"]["previous_takeaway"] == "Each district counts once."
        assert b["neighbors"]["after"][0]["intent"] == "explain@1"
        assert "source:visits" not in b["basis"]
        assert b["basis"]["exhibit:routes"]["preserve"]
        assert b["decision_id"] == "technical"
        assert "style" in b
        assert not s.events


def test_unresolved_claim_warrant_blocked_locally(paper):
    r = record(paper)
    r["claims"]["rank"].pop("warrant")
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        assert plan.scope(s, ["compare@1"])["blockers"]
        authorize(s, ["deduplicate@1"])
        assert plan.brief(s, "deduplicate@1")


def test_feedback_route_is_bound_to_exact_event_and_does_not_edit(paper):
    snapshot(paper)
    with paper.transaction() as s:
        before = manifest(paper.path / "packet")
        authorize(s)
        view = plan.scope(s, ALL[:1])
        data = read_json(EXAMPLE / "request.json")
        s.emit("request", "feedback", [], data)
        assert plan.scope(s, ALL)["blockers"]
        with pytest.raises(ValueError, match="cannot"):
            plan.route(s, "feedback", "expression", ["intent:compare@1"], "Just edit")
        plan.route(s, "feedback", "science", ["claim:rank"], "Narrowing scope.")
        new = plan.overview(s)["feedback"][0]
        assert "intent:compare@1" in new["affected"]
        assert "intent:deduplicate@1" not in new["affected"]
        assert plan.brief(s, "deduplicate@1")
        with pytest.raises(ValueError, match="scope changed"):
            plan.decide(
                s, "d2", ALL[:1], view["scope_sha256"], "F", "Reviewed", "freeze"
            )
        with pytest.raises(ValueError, match="under review"):
            plan.brief(s, "define@1")
        with pytest.raises(ValueError, match="already recorded"):
            plan.route(s, "feedback", "science", ["term:reach"], "New target")
        s.emit(
            "request", "next", [], dict(data, event="clarified", previous="feedback")
        )
        assert plan.overview(s)["feedback"][0]["layer"] == "unassigned"
        with pytest.raises(ValueError, match="changed"):
            plan.route(s, "feedback", "science", ["claim:rank"], "A narrower scope.")
        assert manifest(paper.path / "packet") == before


def test_structure_links_only_the_selected_branch(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        s.emit("request", "move", [], read_json(EXAMPLE / "structure.json"))
        plan.route(
            s, "move", "structure", ["paragraph:comparison"], "Revisit the order."
        )
        assert plan.brief(s, "define@1")
        with pytest.raises(ValueError, match="under review"):
            plan.brief(s, "explain@1")
    r = record(paper)
    r["paragraphs"]["comparison"]["purpose"] = "Lead with the choice between routes."
    save(paper, r)
    snapshot(paper, "b", "a", from_feedback=["move"])
    with paper.transaction() as s:
        report = plan.overview(s, since="a")
        assert report["changes"]["impacted_intents"] == ["compare", "explain"]
        assert report["plan_edits"][0]["linked_edits"] == ["paragraph:comparison"]
        assert plan.brief(s, "deduplicate@1")
        assert report["feedback"][0]["prior_round"]
        assert not report["nodes"]["intent:compare@1"]["decision"]


def test_reopen_is_transitive_and_old_brief_does_not_revive(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        review = authorize(s, ["define@1"], "again", "reopen")
        assert set(review["invalidates"]) == {"intent:" + ref for ref in ALL[:3]}
        authorize(s, ["define@1"], "new")
        assert plan.brief(s, "define@1")["decision_id"] == "new"
        assert plan.brief(s, "deduplicate@1")["decision_id"] == "technical"
        with pytest.raises(ValueError, match="missing"):
            plan.brief(s, "compare@1")


def test_technical_receipts_are_immutable(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        (s.root / "technical/technical.json").write_text("{}")
        with pytest.raises(ValueError, match="receipt changed"):
            plan.brief(s, "define@1")


def test_old_decision_cannot_reappear_after_an_edit_and_reversion(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
    source = paper.path / "packet/districts.md"
    original = source.read_bytes()
    source.write_text("Different population.")
    with paper.transaction() as s:
        view = workflow.changes(s)
        assert view["plan"]["changed"] == ["source:districts"]
        assert view["impacted"] == ["compare", "define", "explain"]
    snapshot(paper, "b", "a")
    source.write_bytes(original)
    snapshot(paper, "c", "b")
    with paper.transaction() as s:
        workflow.reconcile(
            s, "F", "Keep the original.", ["compare", "define", "explain"]
        )
        assert not plan.overview(s, since="a")["changes"]["changed"]
        with pytest.raises(ValueError, match="missing"):
            plan.brief(s, "define@1")
        assert plan.brief(s, "deduplicate@1")


def test_style_does_not_invalidate_technical_scope(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
    r = record(paper)
    r["style"] = "Write in the author's register. Keep necessary caveats."
    save(paper, r)
    snapshot(paper, "b", "a")
    with paper.transaction() as s:
        view = plan.overview(s, since="a")
        assert view["changes"]["style_changed"]
        assert not view["changes"]["changed"]
        assert plan.brief(s, "define@1")["style"] == r["style"]


@pytest.mark.parametrize("mode", ["bytes", "path", "delete", "flag", "unlink"])
def test_visual_anchor_needs_an_exact_separate_decision(paper, mode):
    snapshot(paper)
    r = record(paper)
    if mode == "bytes":
        (paper.path / "packet/routes.svg").write_text("New layout")
    if mode == "path":
        r["exhibits"]["routes"]["path"] = "elsewhere.svg"
    if mode == "delete":
        r["exhibits"].clear()
        r["intents"][1].pop("exhibit_ids")
    if mode == "flag":
        r["exhibits"]["routes"]["protected"] = False
    if mode == "unlink":
        r["intents"][1].pop("exhibit_ids")
    save(paper, r)
    with paper.transaction() as s:
        change = workflow.changes(s)["protected_changes"][0]
        assert change["before"]["file_sha256"]
        assert change["id"] == "routes"
    decision = {
        "actor": "Author",
        "reason": "Reviewed image and caption.",
        "confirmations": {"routes": change["confirmation"]},
    }
    with pytest.raises(ValueError, match="protected exhibit"):
        snapshot(paper, "b", "a")
    with pytest.raises(ValueError, match="protected exhibit"):
        snapshot(
            paper,
            "b",
            "a",
            exhibit_review=dict(decision, confirmations={"routes": "old"}),
        )
    snapshot(paper, "b", "a", exhibit_review=decision)
    with paper.transaction() as s:
        assert plan.overview(s)["exhibit_reviews"][0]["actor"] == "Author"
        assert (s.workspace / "rounds/a/packet/routes.svg").read_bytes() == (
            EXAMPLE / "packet/routes.svg"
        ).read_bytes()


def test_draft_assembles_approved_units_without_mutating_the_packet(paper):
    snapshot(paper)
    with paper.transaction() as s:
        original = manifest(paper.path / "packet")
        with pytest.raises(ValueError, match="technical"):
            draft.proposal(s, "define@1", SENTENCES["define@1"])
        authorize(s)
        with pytest.raises(ValueError, match="prerequisite"):
            wording(s, "compare@1")
        with pytest.raises(ValueError, match="sentence_count"):
            wording(s, "define@1", "We compare reach. We rank routes.")
        with pytest.raises(ValueError, match="term_missing"):
            wording(s, "define@1", "Count the districts.")
        with pytest.raises(ValueError, match="unresolved"):
            draft.assemble(s)
        for name in ALL:
            wording(s, name)
        complete = draft.assemble(s)
        assert complete["source"].count("writer-intent:") == 4
        assert not check_document(
            complete["source"], record(paper), filename="main.md"
        )["issues"]
        assert "jrn_demo" not in complete["source"]
        assert manifest(paper.path / "packet") == original
        assert not s.events
        assert (
            plan.brief(s, "explain@1")["neighbors"]["before"][0]["candidate"]
            == SENTENCES["compare@1"]
        )
        change = "In our pilot, reach means the share of districts served."
        proposal = draft.proposal(s, ALL[0], change)
        assert set(proposal["review_after_change"]) == {
            "intent:compare@1",
            "intent:explain@1",
        }
        with pytest.raises(ValueError, match="scope changed"):
            draft.select(
                s,
                ALL[0],
                change,
                decision_id="reword",
                actor="F",
                reason="Human review",
                expected="outdated",
                meaning_checked=True,
            )
        wording(s, ALL[0], change, "another")
        view = plan.overview(s)
        assert view["nodes"]["intent:deduplicate@1"]["wording"]["current"]
        assert not view["nodes"]["intent:explain@1"]["wording"]["current"]
        assert (
            view["nodes"]["intent:explain@1"]["wording"]["text"]
            == SENTENCES["explain@1"]
        )
        with pytest.raises(ValueError, match="unresolved"):
            draft.assemble(s)


def test_plan_requested_but_incorrect_event_link_rejected(paper):
    snapshot(paper)
    with paper.transaction() as s:
        route(s)
    r = record(paper)
    r["claims"]["audit"]["statement"] = "New question."
    save(paper, r)
    with pytest.raises(ValueError, match="does not reach"):
        snapshot(paper, "b", "a", from_feedback=["suggestion"])
    assert not (paper.path / "rounds/b").exists()


def test_admission_respects_reopened_technical_scope(tmp_path):
    ws = Workspace.create(tmp_path / "w", "study", "draft")
    shutil.copytree(PAIRED / "packet", ws.path / "packet", dirs_exist_ok=True)
    r = record(ws)
    r["plan"] = {
        "question": "How will we compare the methods?",
        "audience": "Lab users",
        "outline": [{"id": "sec", "purpose": "Method", "paragraphs": ["methods-1"]}],
    }
    r["paragraphs"] = {
        "methods-1": {
            "purpose": r["purpose"],
            "reader_question": "Why latency?",
            "takeaway": "We can measure it in the lab.",
        }
    }
    r["intents"][0]["non_claim_reason"] = "Describe a protocol."
    save(ws, r)
    snapshot(ws)
    with ws.transaction() as s:
        name = "comparison-1@1"
        authorize(s, [name])
        s.emit(
            "request",
            "req",
            [],
            read_json(PAIRED / "revision-events.json")[0]["payload"],
        )
        with pytest.raises(ValueError, match="route"):
            workflow.admission(s, "admit", ["req"], ["comparison-1"])
        plan.route(s, "req", "expression", ["intent:" + name], "Wording only")
        admitted = workflow.admission(s, "admit", ["req"], ["comparison-1"])
        workflow._revalidate(s, admitted)
        authorize(s, [name], "new-tech", "reopen")
        with pytest.raises(ValueError, match="technical"):
            workflow._revalidate(s, admitted)
        authorize(s, [name], "newer-tech")
        with pytest.raises(ValueError, match="decision changed"):
            workflow._revalidate(s, admitted)
        with pytest.raises(ValueError, match="existing"):
            draft.assemble(s)


def test_compare_unfrozen_outlines_without_new_rounds(paper):
    before = (paper.path / "ledger.json").read_bytes()
    first = plan.working(paper)
    assert first["working"] and first["changes"] is None
    assert before == (paper.path / "ledger.json").read_bytes()
    assert not list((paper.path / "rounds").iterdir())
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
    r = record(paper)
    r["plan"]["outline"][0]["paragraphs"].reverse()
    save(paper, r)
    comparison = plan.working(paper)
    assert comparison["changes"]["from_round"] == "a"
    assert comparison["nodes"]["intent:compare@1"]["review"]
    assert not comparison["nodes"]["intent:deduplicate@1"]["decision"]
    assert comparison["changes"]["unaffected_intents"] == ["deduplicate"]
    with paper.transaction() as s, pytest.raises(ValueError, match="stale"):
        plan.brief(s, "compare@1")


def test_init_from_question_only(tmp_path):
    ws = Workspace.create(
        tmp_path / "paper",
        "study",
        "question",
        question="Which ranking changes?",
        audience="City planners",
    )
    assert list(plan.working(ws)["nodes"]) == ["question"]
    snapshot(ws)
    with ws.transaction() as s:
        assert plan.overview(s)["planning_only"]
        assert not plan.overview(s)["technical_decisions"]
        with pytest.raises(ValueError):
            draft.assemble(s)


def technical_target(s, target, key, outcome="freeze"):
    view = plan.scope(s, [target], targets=True)
    return plan.decide(
        s,
        key,
        [target],
        view["scope_sha256"],
        "Author",
        "Checked counts.",
        outcome,
        targets=True,
    )


def test_freeze_claim_before_any_intents_and_reopen_only_its_dependents(paper):
    r = record(paper)
    items = r.pop("intents")
    r["intents"] = []
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        technical_target(s, "claim:rank", "rank-only")
        assert plan.overview(s)["nodes"]["claim:rank"]["decision"] == "rank-only"
        with pytest.raises(ValueError):
            draft.assemble(s)
    r["intents"] = items
    save(paper, r)
    snapshot(paper, "b", "a")
    with paper.transaction() as s:
        assert plan.overview(s)["nodes"]["claim:rank"]["decision"] == "rank-only"
        assert not s.state["debt"]
        with pytest.raises(ValueError, match="missing"):
            plan.brief(s, "compare@1")
        authorize(s)
        technical_target(s, "claim:rank", "revisit", "reopen")
        assert plan.brief(s, "deduplicate@1")
        assert any("reopened" in m for m in plan.scope(s, ["compare@1"])["blockers"])
        with pytest.raises(ValueError, match="resolve"):
            authorize(s, ["compare@1"], "fail")
        technical_target(s, "claim:rank", "checked")
        with pytest.raises(ValueError):
            plan.brief(s, "compare@1")
        authorize(s, ALL[:3], "renewed")
        assert plan.brief(s, "compare@1")["decision_id"] == "renewed"


def test_offline_html_treats_the_manuscript_and_feedback_as_data(paper):
    from rka_writer.map_view import render

    hostile = "</script><img src=x onerror=alert(1)> & markup"
    r = record(paper)
    r["plan"]["question"] = hostile
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        req = read_json(EXAMPLE / "request.json")
        req["summary"] = hostile
        s.emit("request", "q", [], req)
        route_reason = "Do not execute this."
        plan.route(s, "q", "science", ["claim:rank"], route_reason)
        before = manifest(paper.path)
        html = render(plan.overview(s))
        assert hostile not in html and route_reason in html and r"\u003c/script" in html
        assert html.count("</script>") == 2
        assert "innerHTML" not in html and "default-src 'none'" in html
        assert manifest(paper.path) == before


@pytest.mark.parametrize(
    "state",
    [
        "ready",
        "stale",
        "contradicted",
        "revision",
        "inactive",
        "foreign",
        "unrelated",
        "unassessed",
    ],
)
def test_core_snapshot_does_not_conflate_fidelity_with_currency_or_support(
    paper, state
):
    from rka_writer.map_view import render

    r = record(paper)
    entries = {
        k: read_json(EXAMPLE / "core" / (k + ".json")) for k in ("journal", "scoped")
    }
    r["plan"]["source_project_id"] = "prj_demo_library"
    r["plan"]["claim_sources"]["rank"] = ["observation"]
    r["evidence"]["districts"].update(path="journal.json", snapshot={"kind": "journal"})
    r["evidence"]["observation"] = {
        "source_id": "clm_demo_comparison",
        "snapshot": {"kind": "claim", "journal": "districts", "scope_revision": 1},
        "path": "scoped.json",
        "scope": "Pilot only",
        "locator": "A and B",
    }
    c = entries["scoped"]
    j = entries["journal"]
    j["content"] += " Hidden journal text."
    if state == "stale":
        c["stale"] = True
    if state == "contradicted":
        c["contradicted"] = True
    if state == "revision":
        c["scope_revision"] = 2
    if state == "inactive":
        j["status"] = "draft"
    if state == "foreign":
        c["project_id"] = "prj_other"
    if state == "unrelated":
        c["source_entry_id"] = "jrn_elsewhere"
    if state == "unassessed":
        c["evidence_status"] = "unassessed"
    for key, data in entries.items():
        (paper.path / "packet" / (key + ".json")).write_bytes(dump(data))
    save(paper, r)
    if state in ("foreign", "unrelated"):
        with pytest.raises(ValueError):
            snapshot(paper)
        return
    snapshot(paper)
    with paper.transaction() as s:
        view = plan.overview(s)
        assert "Hidden journal text" not in render(view)
        assert view["nodes"]["source:observation"]["depends_on"] == ["source:districts"]
        assert not view["nodes"]["intent:deduplicate@1"]["review"]
        assert (
            view["nodes"]["source:observation"]["content"]["observed"]["verified"]
            is True
        )
        if state == "ready":
            authorize(s)
            assert (
                plan.brief(s, "compare@1")["basis"]["source:observation"]["observed"][
                    "scope_revision"
                ]
                == 1
            )
        elif state == "unassessed":
            assert view["nodes"]["intent:compare@1"]["review"]
            assert (
                "unassessed"
                in view["nodes"]["source:observation"]["content"]["observed"].values()
            )
        else:
            assert view["nodes"]["intent:compare@1"]["review"]
            with pytest.raises(ValueError, match="resolve"):
                authorize(s)


def test_revert_does_not_silently_reactivate_old_dependent_wording(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        for ref in ALL:
            wording(s, ref)
        wording(
            s, ALL[0], "Reach describes the share of districts served.", "different"
        )
        wording(s, ALL[0], SENTENCES[ALL[0]], "restore")
        view = plan.overview(s)
        assert not view["nodes"]["intent:compare@1"]["wording"]["current"]
        assert (
            draft.assemble(s, section="method")["source"].count("writer-intent:") == 1
        )
        with pytest.raises(ValueError, match="unresolved"):
            draft.assemble(s)


def test_partial_author_review_leaves_unrelated_debt_open(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
    r = record(paper)
    r["plan"]["audience"] = "Public library staff."
    save(paper, r)
    snapshot(paper, "b", "a")
    with paper.transaction() as s:
        workflow.reconcile(s, "F", "Only the independent log check.", ["deduplicate"])
        authorize(s, ["deduplicate@1"], "log-only")
        assert plan.brief(s, "deduplicate@1")
        assert plan.overview(s)["open_debt"][0]["intents"] == [
            "compare",
            "define",
            "explain",
        ]
        assert plan.scope(s, ALL[:3])["blockers"]


def test_same_text_reselection_does_not_reopen_other_sentences(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        for name in ALL:
            wording(s, name)
        before = draft.assemble(s)
        wording(s, ALL[0], key="keep")
        assert draft.assemble(s)["source_sha256"] == before["source_sha256"]


def test_open_plan_cannot_lose_protected_exhibit_across_rounds(paper):
    snapshot(paper)
    r = record(paper)
    r["exhibits"]["routes"]["protected"] = False
    save(paper, r)
    working = plan.working(paper)
    assert working["changes"]["protected_changes"][0]["before"]["exhibit"]["protected"]
    with paper.transaction() as s:
        digest = workflow.changes(s)["protected_changes"][0]["confirmation"]
    (paper.path / "packet/routes.svg").write_text("Changed after the review.")
    with pytest.raises(ValueError, match="protected exhibit"):
        snapshot(
            paper,
            "replaced",
            "a",
            exhibit_review={
                "actor": "F",
                "reason": "Earlier change",
                "confirmations": {"routes": digest},
            },
        )


def test_manual_source_changes_report_reached_intents_but_preserve_author_words(paper):
    r = record(paper)
    r["manuscript"] = "main.md"
    save(paper, r)
    source = paper.path / "packet/main.md"
    original = "".join(
        f"<!-- writer-intent: {name} | {r['intents'][i]['text']} -->\n{words}\n"
        for i, (name, words) in enumerate(SENTENCES.items())
    )
    source.write_text(original)
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
    original = source.read_bytes()
    human = original.replace(b"We measure reach", b"The city measures reach")
    source.write_bytes(human)
    with paper.transaction() as s:
        impact = workflow.changes(s)
        assert [x["intent_id"] for x in impact["manual_edits"]] == ["define"]
        assert impact["impacted"] == ["compare", "define", "explain"]
        assert impact["plan"]["direct_text_edits"] == ["define"]
        assert impact["plan"]["impacted_intents"] == impact["impacted"]
        assert impact["plan"]["unaffected_intents"] == ["deduplicate"]
    snapshot(paper, "b", "a")
    with paper.transaction() as s:
        view = plan.overview(s, since="a")
        assert view["changes"]["direct_text_edits"] == ["define"]
        assert view["changes"]["unaffected_intents"] == ["deduplicate"]
        assert s.state["debt"][0]["intents"] == ["compare", "define", "explain"]
        workflow.reconcile(s, "F", "Rechecked the definition.", ["define"])
        assert not plan.overview(s)["nodes"]["intent:compare@1"]["decision"]
        assert plan.brief(s, "deduplicate@1")
        assert source.read_bytes() == human
        assert (s.workspace / "rounds/a/packet/main.md").read_bytes() == original


def test_working_comparison_shows_the_actual_approval_boundary(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
    old = record(paper)
    old["plan"]["claim_sources"]["rank"] = ["visits"]
    save(paper, old)
    view = plan.working(paper)
    assert view["changes"]["changed"] == ["claim:rank"]
    assert view["changes"]["impacted_intents"] == ["compare", "define", "explain"]
    assert not view["technical_decisions"]
    assert not any(n.get("decision") for n in view["nodes"].values())


def test_wording_preview_shows_context_and_keeps_style_advice_optional(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        text = "We use reach to mean the fraction of all districts that a route visits."
        observation = draft.proposal(s, "define@1", text)["reading_preview"]
        assert observation["advisory"] and observation["reader_question"]
        wording(s, "define@1", text)
        wording(s, "compare@1")
        option = draft.proposal(
            s, "explain@1", "Districts in the pilot differed in population."
        )
        assert (
            option["reading_preview"]["sentences"][0]["text"] == SENTENCES["compare@1"]
        )
        assert option["reading_preview"]["sentences"][1]["target"]
        assert option["reading_preview"]["advisory"]
        with pytest.raises(ValueError, match="negation_changed"):
            draft.proposal(
                s, "compare@1", "Route A did not serve more districts in the pilot."
            )


def test_stored_feedback_route_cannot_change_by_editing_ledger(paper):
    snapshot(paper)
    with paper.transaction() as s:
        route(s)
    data = read_json(paper.path / "ledger.json")
    data["feedback_routes"]["suggestion"]["targets"] = ["claim:audit"]
    (paper.path / "ledger.json").write_bytes(dump(data))
    with (
        paper.transaction() as s,
        pytest.raises(ValueError, match="routed request changed"),
    ):
        plan.overview(s)


def test_locked_fragment_cannot_be_lost_on_reselection(paper):
    r = record(paper)
    r["locked_spans"] = ["share of districts served"]
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        wording(s, "define@1")
        with pytest.raises(ValueError, match="protected passage"):
            draft.proposal(
                s, "define@1", "We measure reach by the fraction of the city covered."
            )
        assert (
            plan.overview(s)["nodes"]["intent:define@1"]["wording"]["text"]
            == SENTENCES["define@1"]
        )


def test_cli_blank_forms_bind_a_preview_and_never_decide_for_the_author(paper):
    from rka_writer.__main__ import parser, run

    def cli(*args):
        return run(parser().parse_args(["--workspace", str(paper.path), *args]))

    snapshot(paper)
    f = paper.path / "form.json"
    view = cli("technical", "--targets", "claim:rank", "--form", str(f))
    assert read_json(f) == {
        "decision_id": "",
        "reason": "",
        "actor": "",
        "outcome": None,
        "expected": view["scope_sha256"],
    }
    with pytest.raises(FileExistsError):
        cli("technical", "--targets", "claim:rank", "--form", str(f))
    with pytest.raises(ValueError, match="outside"):
        cli(
            "technical",
            "--targets",
            "claim:rank",
            "--form",
            str(paper.path / "packet/f.json"),
        )
    assert not cli("map")["technical_decisions"]
    with paper.transaction() as s:
        authorize(s)
    candidate = paper.path / "sentence.txt"
    candidate.write_text(SENTENCES[ALL[0]])
    form = paper.path / "words.json"
    cmd = ["sentence", "--intent", ALL[0], "--input", str(candidate)]
    view = cli(*cmd, "--form", str(form))
    assert read_json(form)["meaning_checked"] is False
    assert read_json(form)["expected"] == view["scope_sha256"]
    with pytest.raises(ValueError, match="meaning check"):
        cli(*cmd, "--decision", str(form))
    assert "wording" not in cli("map")["nodes"]["intent:define@1"]


def test_wording_comparison_separates_retained_text_from_readiness(paper):
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        for ref in ALL:
            wording(s, ref)
    snapshot(paper, "b", "a")
    with paper.transaction() as s:
        alternate = "We measure reach by the share of districts visited on the route."
        wording(s, "define@1", alternate, "again")
        changes = plan.overview(s, since="a")["changes"]
        assert changes["unchanged_protected"] == ["Route comparison"]
        assert changes["wording"]["edits"] == [
            {
                "ref": "intent:define@1",
                "before": SENTENCES["define@1"],
                "after": alternate,
            }
        ]
        assert len(changes["wording"]["identical"]) == 3
        assert changes["wording"]["under_review"] == [
            "intent:compare@1",
            "intent:explain@1",
        ]
        assert draft.assemble(s, section="method")["section"] == "method"


def _place_drawing(paper, source):
    folder = paper.path / "packet"
    r = record(paper)
    r["exhibits"]["routes"]["locator"] = "fig:routes"
    save(paper, r)
    (folder / "alternate.svg").write_text("<svg>Other arrangement</svg>")
    path = folder / "results.tex"
    path.write_text(source)
    snapshot(paper)
    return path


@pytest.mark.parametrize(
    "old,new",
    [
        (
            r"\showgraphic[ht]{0.9}{routes.svg}{See \ref{fig:other}.}{fig:routes}",
            r"\showgraphic[ht]{0.9}{alternate.svg}{See \ref{fig:other}.}{fig:routes}",
        ),
        (
            r"\begin{figure}\includegraphics[width=.9\linewidth]{routes.svg}\caption{Routes}\label{fig:routes}\end{figure}",
            r"\begin{figure}\includegraphics{alternate.svg}\label{fig:routes}\end{figure}",
        ),
        (r"\layout{routes.svg}{A}{fig:routes}", "% No diagram here."),
        (r"\layout{routes.svg}{A}{fig:routes}", r"\layout{\name}{A}{fig:routes}"),
        (
            r"\layout{routes.svg}{A}{fig:routes}",
            r"\layout{../routes.svg}{A}{fig:routes}",
        ),
        (
            r"\layout{routes.svg}{A}{fig:routes}",
            r"\layout{routes.svg}{A}{fig:routes}"
            + "\n"
            + r"\layout{alternate.svg}{B}{fig:routes}",
        ),
    ],
)
def test_protected_tex_use_changes_even_when_the_old_file_survives(paper, old, new):
    path = _place_drawing(paper, old)
    path.write_text(new)
    with paper.transaction() as session:
        impact = workflow.changes(session)
        assert impact["files"] == ["results.tex"]
        assert impact["impacted"] == ["compare", "explain"]
        assert impact["plan"]["unaffected_intents"] == ["deduplicate", "define"]
        item = impact["protected_changes"][0]
        assert item["before"]["file_sha256"] == item["after"]["file_sha256"]
        assert item["placement"]["before"][0]["path"] == "routes.svg"
        assert item["placement"]["reason"]
        decision = {
            "actor": "Author",
            "reason": "Compared the current rendering.",
            "confirmations": {"routes": item["confirmation"]},
        }
    pending = plan.working(paper)["changes"]
    assert pending["protected_changes"] == [item]
    assert not pending["unchanged_protected"]
    assert pending["impacted_intents"] == ["compare", "explain"]
    with pytest.raises(ValueError, match="protected exhibit"):
        snapshot(paper, "b", "a")
    # Changing the replacement after the preview invalidates the decision.
    if "different file" in item["placement"]["reason"]:
        (path.parent / "alternate.svg").write_text("Updated asset")
        with pytest.raises(ValueError, match="protected exhibit"):
            snapshot(paper, "b", "a", exhibit_review=decision)
        (path.parent / "alternate.svg").write_text("<svg>Other arrangement</svg>")
    snapshot(paper, "b", "a", exhibit_review=decision)
    with paper.transaction() as session:
        assert session.state["debt"][-1]["intents"] == ["compare", "explain"]
        assert workflow.changes(session)["protected_changes"] == []


def test_caption_and_citation_edits_keep_the_selected_artwork(paper):
    line = r"\showgraphic[ht]{0.9}{routes.svg}{See \ref{fig:other}.}{fig:routes}"
    path = _place_drawing(paper, line)
    path.write_text(
        "\n".join(
            [
                r"% \showgraphic{alternate.svg}{Comment}{fig:routes}",
                "As shown in " + r"\ref{fig:routes}.",
                r"\showgraphic{alternate.svg}{Compare \ref{fig:routes}.}{fig:other}",
                line.replace("See", "Examine"),
            ]
        )
    )
    with paper.transaction() as session:
        change = workflow.changes(session)
        assert not change["protected_changes"]
        assert change["files"] == ["results.tex"]
    snapshot(paper, "b", "a")
    assert plan.working(paper, since="a")["changes"]["unchanged_protected"] == [
        "Route comparison"
    ]


def test_visual_change_follows_the_actual_figure_path(paper):
    r = record(paper)
    art = r["exhibits"]["routes"]
    art.update(locator="fig:comparison", path="assets/routes.svg")
    save(paper, r)
    folder = paper.path / "packet"
    (folder / "assets").mkdir()
    (folder / "routes.svg").rename(folder / "assets/routes.svg")
    f = folder / "section.tex"
    f.write_text(
        "\\begin{figure}\n\\includegraphics{routes.svg}\n\\label{fig:comparison}\n\\end{figure}\n"
    )
    snapshot(paper)
    (folder / "routes.svg").write_text("Same name, different location.")
    with paper.transaction() as session:
        entry = workflow.changes(session)["protected_changes"][0]
        assert not entry["placement"]["after"][0]["path"]
        assert "cannot be resolved" in entry["placement"]["reason"]


def test_missing_figure_approval_cannot_cover_a_later_source_edit(paper):
    path = _place_drawing(paper, r"\layout{routes.svg}{Original}{fig:routes}")
    path.write_text("% Missing diagram")
    with paper.transaction() as session:
        notice = workflow.changes(session)["protected_changes"][0]
    assert "missing" in notice["placement"]["reason"]
    path.write_text("% Different source, label still missing")
    with pytest.raises(ValueError, match="protected exhibit"):
        snapshot(
            paper,
            "b",
            "a",
            exhibit_review={
                "actor": "Author",
                "reason": "Reviewed the earlier omission.",
                "confirmations": {"routes": notice["confirmation"]},
            },
        )


def test_existing_decisions_replay_the_original_versioned_order(paper):
    # A historical record refers to the version of the preceding sentence.
    # Verify it in place while new reviews use a stable identity for adjacency.
    snapshot(paper)
    with paper.transaction() as s:
        original = authorize(s, ["explain@1"])
        old = plan.project(
            record(paper), manifest(paper.path / "packet"), versioned_order=True
        )
        ref = "intent:explain@1"
        legacy = dict(original)
        del legacy["order_basis"]
        legacy["fingerprints"] = {ref: plan._fingerprint(s, old, ref)}
        assert legacy["fingerprints"] != original["fingerprints"]
        s.state["technical_decisions"] = [legacy]
        (s.root / "technical/technical.json").write_bytes(dump(legacy))
        assert plan.overview(s)["nodes"][ref]["decision"] == legacy["id"]


def test_context_claim_traces_meaning_through_a_real_selection_and_assembly(paper):
    r = record(paper)
    r["paragraphs"]["records"].pop("claim_ids")
    r["intents"][-1]["context_claim_ids"] = ["audit"]
    for k in ("actor", "object"):
        r["claims"]["audit"].pop(k)
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s)
        assert "claim:audit" in plan.brief(s, "deduplicate@1")["basis"]
        for ref in ALL:
            wording(s, ref)
        assert SENTENCES["deduplicate@1"] in draft.assemble(s)["source"]
    r["claims"]["audit"]["condition"] = "Within a single visit."
    save(paper, r)
    assert plan.working(paper)["changes"]["impacted_intents"] == ["deduplicate"]
    snapshot(paper, "b", "a")
    with paper.transaction() as s:
        observed = plan.overview(s)["nodes"]
        assert not observed["intent:deduplicate@1"]["wording"]["current"]
        assert observed["intent:compare@1"]["wording"]["current"]


def test_explicit_literal_checks_are_not_silently_reinterpreted_as_context(paper):
    r = record(paper)
    r["intents"][-1]["claim_ids"] = ["audit"]
    save(paper, r)
    snapshot(paper)
    with paper.transaction() as s:
        authorize(s, ["deduplicate@1"])
        with pytest.raises(ValueError, match="claim_changed"):
            draft.proposal(s, "deduplicate@1", "The team checks the log.")
    r["claims"]["audit"].pop("actor")
    save(paper, r)
    assert any(
        "literal check" in g
        for g in plan.working(paper)["nodes"]["intent:deduplicate@1"]["gaps"]
    )
    r["intents"][-1]["context_claim_ids"] = ["audit"]
    save(paper, r)
    with pytest.raises(ValueError, match="reasoning link"):
        plan.working(paper)
