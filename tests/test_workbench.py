"""Local-only Research Workbench tests. No real projects or credentials."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path

import pytest

from rka_writer import plan
from rka_writer.io_utils import dump, manifest, read_json
from rka_writer.workbench import core, store
from rka_writer.workbench.server import Server
from rka_writer.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "docs/examples/argument-map/core"
PID = "prj_demo_library"
JID = "jrn_demo_districts"
CID = "clm_demo_comparison"


class Fake(core.Core):
    """Serve the same scoped response shapes as the public endpoints."""

    def __init__(self):
        super().__init__()
        self.down = False
        self.missing_pack = False
        self.calls = []
        self.data = {
            "notes": [read_json(EXAMPLE / "journal.json")],
            "claims": [read_json(EXAMPLE / "scoped.json")],
            "decisions": [
                {
                    "project_id": PID,
                    "id": "dec_1",
                    "kind": "research_question",
                    "status": "active",
                    "question": "What is the denominator?",
                    "chosen": "All districts.",
                    "scope_version": 1,
                }
            ],
            "experiment-observations": [
                {
                    "project_id": PID,
                    "id": "obs_1",
                    "name": "Count",
                    "summary": "Six stops.",
                    "run_id": "run_a",
                    "locators": [
                        {
                            "project_id": PID,
                            "id": "loc_1",
                            "observation_id": "obs_1",
                            "label": "Sample table, row A",
                        }
                    ],
                }
            ],
            "literature": [
                {
                    "project_id": PID,
                    "id": "lit_1",
                    "title": "Example work",
                    "status": "read",
                }
            ],
        }
        self.pack = {
            "project_id": PID,
            "not_found": {},
            "truncated": False,
            "claim_count": 1,
            "matched_count": 1,
            "claims": [
                {
                    "claim": {"id": CID},
                    "evidence": [
                        {
                            "role": "counterevidence",
                            "observation": {
                                "id": "obs_1",
                                "summary": "A different count.",
                            },
                            "locators": [{"id": "loc_1"}],
                        }
                    ],
                    "warnings": [
                        {"code": "check_time", "message": "Check the earlier report."}
                    ],
                }
            ],
        }

    def _read(self, path, project=None, params=None, *, pack=None, max_bytes=None):
        self.calls.append((path, project, params, pack))
        if self.down:
            raise core.Unavailable("unreachable")
        if path == "capabilities":
            assert not project
            info = {
                "core": {
                    "name": "rka-core",
                    "contract": "rka-core/v1",
                    "version": "3.1.0",
                },
                "embedding": {"index_status": "failed", "search_mode": "lexical"},
            }
        elif path == "projects":
            assert not project
            info = [{"id": PID, "name": "Fictional testbed"}]
        elif path == "research-map":
            assert project == PID
            info = {
                "research_questions": [
                    {"id": "dec_1"},
                    {"id": "dec_1"},
                    {"id": "dec_2"},
                ]
            }
        else:
            assert project == PID
            table, _, key = path.partition("/")
            if pack:
                assert path == "graph/claim-verification-pack" and pack == CID
                if self.missing_pack:
                    raise core.Unavailable("missing")
                info = self.pack
            elif key:
                row = next((r for r in self.data[table] if r["id"] == key), None)
                if not row:
                    raise core.Unavailable("missing record")
                info = row
            else:
                i = params["offset"]
                info = self.data[table][i : i + params["limit"]]
        raw = json.dumps(info, ensure_ascii=False).encode()
        return raw, core.parse(raw)


@pytest.fixture
def library(tmp_path):
    return store.Library(tmp_path / "work", Fake())


@pytest.fixture
def sample(library):
    return library.create(sample=True)


def new(library):
    return library.create(
        title="A paper",
        question="How should we measure reach?",
        audience="Transit planners",
        project_id=PID,
    )


def args(state):
    return {
        "paper": state["paper"]["id"],
        "branch": state["branch"],
        "base": state["head"],
    }


def current(s):
    return {"paper": s["paper"]["id"], "base": s["head"]}


def apply(lib, s, cmd, **kwargs):
    selection = {**args(s), "cmd": cmd, **kwargs}
    v = lib.change(**selection)
    return lib.change(**selection, preview=v["preview"])


def edit(lib, s, ref, **values):
    return apply(lib, s, {"op": "edit", "ref": ref, "values": values})


def add(lib, s, kind, parent=None, **values):
    return apply(
        lib, s, {"op": "add", "kind": kind, "parent": parent, "values": values}
    )


def adopt(lib, s, other, **resolutions):
    cmd = {
        "op": "adopt",
        "other": other["branch"],
        "head": other["head"],
        "resolutions": resolutions,
    }
    return apply(lib, s, cmd, reason="This order fits our reader.")


def capture_command(lib, s, kind="claim", role="support", claim=None):
    key = lib.core.data[core.ROUTES[kind]][0]["id"]
    result = lib.inspect(s["paper"]["id"], kind, key)
    return {
        "op": "bind",
        "kind": kind,
        "key": key,
        "basis": result["basis"],
        "verification_sha256": result["verification_sha256"],
        "role": role,
        "claim": claim,
        "scope": "Pilot week.",
        "locator": "Local test table",
        "observation_locator": "loc_1" if kind == "observation" else None,
    }


def confirm(lib, s, refs, outcome="freeze"):
    body = {**current(s), "targets": refs, "outcome": outcome}
    view = lib.technical(**body)
    return lib.technical(
        **body,
        actor="Example author",
        reason="Checked this scope.",
        expected=view["expected"],
    )


def test_scope_of_a_claim_changes_only_when_researcher_marks_it_central(
    library, sample
):
    cmd = {
        "op": "edit",
        "ref": "claim:audit",
        "values": {"statement": "Review repeat records."},
    }
    local = library.change(**args(sample), cmd=cmd)
    assert local["change"]["impacted_intents"] == ["deduplicate"]
    alternative = library.fork(**args(sample), name="Lead with integrity")
    alternative = edit(library, alternative, "spine", spine_claim_ids=["audit"])
    assert alternative["nodes"]["spine"]["depends_on"] == ["question", "claim:audit"]
    global_change = library.change(**args(alternative), cmd=cmd)
    assert "spine" in global_change["change"]["downstream"]
    assert len(global_change["change"]["impacted_intents"]) == 4
    assert not global_change["change"]["unaffected_intents"]
    assert library.read(sample["paper"]["id"])["record"] == sample["record"]
    with pytest.raises(ValueError, match="from the narrative"):
        edit(library, alternative, "spine", spine_claim_ids=["missing"])
    detached = apply(library, alternative, {"op": "remove", "ref": "spine"})
    assert "spine_claim_ids" not in detached["record"]["plan"]


def test_no_prose_from_exploration_to_scoped_decision(library):
    s = new(library)
    p = s["paper"]["id"]
    assert list(s["nodes"]) == ["question"]
    cmd = capture_command(library, s)
    before = manifest(library.root / p)
    view = library.change(**args(s), cmd=cmd)
    assert manifest(library.root / p) == before
    assert len(view["change"]["changed"]) == 2
    s = apply(library, s, cmd)
    claim_source = s["focus"][7:]
    assert len(s["record"]["evidence"]) == 2
    with pytest.raises(ValueError):
        library.read("../other")
    s = add(
        library,
        s,
        "claim",
        statement="The rankings differ.",
        warrant="Districts differ.",
        condition="Pilot only",
        sources=[claim_source],
        relations={claim_source: "support"},
    )
    claim = s["focus"]
    s = edit(
        library, s, "spine", spine="Interpret the discrepancy before the comparison."
    )
    s = add(library, s, "section", title="Results", purpose="Show the ranking.")
    section = s["focus"][8:]
    s = add(
        library,
        s,
        "paragraph",
        section,
        purpose="Compare plans.",
        reader_question="Which route?",
        takeaway="Different criteria.",
        claim_ids=[claim[6:]],
    )
    para = s["focus"]
    s = add(
        library,
        s,
        "intent",
        para[10:],
        text="State the comparison.",
        evidence_use_ids=[claim_source],
    )
    ref = s["focus"]
    library.snapshot(**current(s))
    assert not library.review(**current(s))["decisions"]
    auth = confirm(library, s, [ref])
    assert list(auth["fingerprints"]) == [ref]
    with Workspace(library.root / p).transaction() as session:
        info = plan.brief(session, ref[7:])
        assert info["spine"] == s["record"]["plan"]["spine"]
        assert info["decision_id"] == auth["id"]
        assert "source:" + claim_source in info["basis"]
    assert not (library.root / p / "packet/main.md").exists()
    assert not (library.root / p / "packet/main.tex").exists()
    assert not library.review(**current(s))["status"][claim]["decision"]
    assert not library.review(**current(s))["status"][para]["decision"]


def test_review_and_save_are_different_actions(library, sample):
    s = sample
    cmd = {
        "op": "edit",
        "ref": "paragraph:comparison",
        "values": {"purpose": "Develop the contrast."},
    }
    before = manifest(library.root / s["paper"]["id"])
    first = library.change(**args(s), cmd=cmd)
    assert first["change"]["impacted_intents"] == ["compare", "explain"]
    assert first["change"]["unaffected_intents"] == ["deduplicate", "define"]
    with pytest.raises(store.Conflict):
        library.change(
            **args(s),
            cmd={**cmd, "values": {"purpose": "Elsewhere"}},
            preview=first["preview"],
        )
    assert before == manifest(library.root / s["paper"]["id"])
    after = apply(library, s, cmd)
    with pytest.raises(store.Conflict):
        library.change(**args(s), cmd=cmd, preview=first["preview"])
    restored = store.Library(library.root, library.core).read(s["paper"]["id"])
    assert restored["record"] == after["record"]
    assert restored["history"][1]["id"] == s["head"]


@pytest.mark.parametrize("kind", core.ROUTES)
def test_each_public_entity_is_directly_scoped_and_pinned(library, kind):
    s = new(library)
    p = s["paper"]["id"]
    assert len(library.browse(p, kind)["rows"]) == 1
    cmd = capture_command(library, s, kind)
    updated = apply(library, s, cmd)
    key = updated["focus"][7:]
    meta = updated["record"]["evidence"][key]
    selected = library.source(p, "main", key)
    assert meta["source_id"] == cmd["key"] and meta["origin"] == library.core.origin
    assert selected["sha256"] == meta["captured_sha256"] == cmd["basis"][cmd["key"]]
    assert selected["kind"] == kind
    assert meta["retrieved_at"] and meta["locator"]
    assert {
        x[1] for x in library.core.calls if x[0] not in {"projects", "capabilities"}
    } == {PID}
    library.core.down = True
    assert library.source(p, "main", key) == selected
    assert all(
        r["status"] == "unknown" for r in library.check(**args(updated))["sources"]
    )
    assert (
        edit(library, updated, "question", audience="Editors")["record"]["plan"][
            "audience"
        ]
        == "Editors"
    )


def test_no_read_from_default_or_unselected_project(library):
    with pytest.raises(ValueError):
        library.create(title="X", question="Why?", project_id="prj_different")
    assert library.papers() == []
    local = library.create(sample=True)
    with pytest.raises(ValueError):
        library.browse(local["paper"]["id"], "claim")
    with pytest.raises(ValueError):
        library.core.fetch(PID, "journal", "../notes")
    for bad in (
        "https://example.org",
        "http://example.org:9712",
        "http://user:pass@localhost:9712",
        "http://127.0.0.1:9712/extra",
        "http://0.0.0.0:9712",
    ):
        with pytest.raises(ValueError):
            core.Core(bad)


@pytest.mark.parametrize("corrupt", ["id", "outer", "child", "journal", "scope"])
def test_wrong_project_or_parent_is_not_selectable(library, corrupt):
    p = new(library)["paper"]["id"]
    d = library.core.data
    if corrupt == "child":
        d["experiment-observations"][0]["locators"][0]["project_id"] = "other"
    if corrupt == "scope":
        d["claims"][0]["scope_contract"]["claim_id"] = "clm_fake"
    if corrupt == "outer":
        d["claims"][0]["project_id"] = "other"
    if corrupt == "id":
        d["claims"][0]["id"] = "clm_not_available"
    if corrupt == "journal":
        d["notes"][0]["project_id"] = "other"
    with pytest.raises(core.Unavailable):
        if corrupt == "child":
            library.inspect(p, "observation", "obs_1")
        else:
            library.inspect(p, "claim", CID)
    assert library.read(p)["record"]["evidence"] == {}


@pytest.mark.parametrize("field", ["source", "parent", "pack"])
def test_drift_after_preview_prevents_capture(library, field):
    s = new(library)
    cmd = capture_command(library, s)
    before = manifest(library.root / s["paper"]["id"])
    preview = library.change(**args(s), cmd=cmd)["preview"]
    if field == "source":
        library.core.data["claims"][0]["content"] = "Different"
    if field == "parent":
        library.core.data["notes"][0]["content"] = "Earlier response."
    if field == "pack":
        library.core.pack["claims"][0]["warnings"].clear()
    with pytest.raises(ValueError, match="changed after inspection"):
        library.change(**args(s), cmd=cmd, preview=preview)
    assert manifest(library.root / s["paper"]["id"]) == before


def test_a_live_review_can_recover_from_an_outage_without_changing_the_record(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s))
    library.snapshot(**current(s))
    library.core.down = True
    hold = library.technical(**current(s), targets=[s["focus"]], outcome="freeze")
    assert hold["blockers"]
    assert {row["status"] for row in library.review(**current(s))["checks"]} == {
        "unknown"
    }
    library.core.down = False
    confirmed = confirm(library, s, [s["focus"]])
    assert confirmed["outcome"] == "freeze"
    assert all(
        row["status"] == "current" for row in library.review(**current(s))["checks"]
    )
    assert library.read(s["paper"]["id"])["record"] == s["record"]


def test_missing_verification_can_be_selected_and_keeps_the_claim_open(library):
    s = new(library)
    library.core.missing_pack = True
    s = apply(library, s, capture_command(library, s))
    assert any("verification report" in gap for gap in s["nodes"][s["focus"]]["gaps"])
    library.core.missing_pack = False
    s = apply(library, s, capture_command(library, s))
    assert not s["nodes"][s["focus"]]["gaps"]


def test_source_recheck_is_read_only_and_blocks_changed_basis(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s))
    ref = s["focus"]
    library.snapshot(**current(s))
    view = library.technical(**current(s), targets=[ref], outcome="freeze")
    assert not view["blockers"]
    library.core.data["notes"][0]["status"] = "superseded"
    after = library.check(**args(s))
    assert {v["status"] for v in after["sources"]} == {"current", "changed"}
    with pytest.raises(store.Conflict):
        library.technical(
            **current(s),
            targets=[ref],
            outcome="freeze",
            expected=view["expected"],
            actor="Demo",
            reason="Checked",
        )
    view = library.technical(**current(s), targets=[ref], outcome="freeze")
    assert view["blockers"]
    assert confirm(library, s, ["question"])["outcome"] == "freeze"


def test_browse_follows_journal_to_claim_to_active_evidence(library):
    s = new(library)
    paper = s["paper"]["id"]
    claims = library.browse(paper, "claim", journal=JID)
    assert claims["rows"][0]["id"] == CID
    assert library.core.calls[-1][2]["source_entry_id"] == JID
    observations = library.browse(paper, "observation", claim=CID)
    assert observations["rows"][0]["id"] == "obs_1"
    assert library.core.calls[-1][2]["claim_id"] == CID
    with pytest.raises(ValueError, match="active link"):
        library.inspect(paper, "observation", "obs_1", linked_claim=CID)
    relation = {
        "claim_id": CID,
        "observation_id": "obs_1",
        "status": "active",
        "project_id": PID,
    }
    library.core.data["experiment-observations"][0]["claim_relations"] = [relation]
    details = library.inspect(paper, "observation", "obs_1", linked_claim=CID)
    assert details["rows"][0]["fields"]["claim_relations"] == [relation]
    relation["status"] = "revoked"
    with pytest.raises(ValueError, match="active link"):
        library.inspect(paper, "observation", "obs_1", linked_claim=CID)
    library.core.data["claims"][0]["source_entry_id"] = "jrn_unrelated"
    with pytest.raises(core.Unavailable):
        library.browse(paper, "claim", journal=JID)
    assert library.read(paper)["record"]["evidence"] == {}


def test_observation_requires_exact_locator(library):
    s = new(library)
    cmd = capture_command(library, s, "observation")
    with pytest.raises(ValueError, match="locator"):
        apply(library, s, {**cmd, "observation_locator": "other"})
    data = apply(library, s, cmd)
    assert (
        data["record"]["evidence"][data["focus"][7:]]["snapshot"]["locator_id"]
        == "loc_1"
    )


def test_evidence_roles_are_per_claim_not_assumed(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s))
    key = s["focus"][7:]
    s = add(
        library,
        s,
        "claim",
        statement="Test.",
        warrant="Check.",
        sources=[key],
        relations={key: "counterevidence"},
    )
    assert any("support" in x for x in s["nodes"][s["focus"]]["gaps"])
    library.snapshot(**current(s))
    assert library.technical(**current(s), targets=[s["focus"]], outcome="freeze")[
        "blockers"
    ]


def test_proposals_discussion_and_handoff_do_not_authorize_changes(library, sample):
    s = sample
    before = library.root / s["paper"]["id"] / "packet"
    old = manifest(before)
    answers = [
        ("What supports this?", "basis"),
        ("哪些段落会受影响？", "impact"),
        ("What is missing?", "review"),
        ("What should the reader understand?", "reader"),
        ("把段落目的改成引出不同的统计口径。", "proposal"),
    ]
    for msg, topic in answers:
        s = library.discuss(
            **args(s), ref="paragraph:comparison", message=msg, channel="question"
        )
        assert s["discussion"][-1]["reply"]["topic"] == topic
    assert old == manifest(before)
    msg = s["discussion"][-1]
    s = library.discuss(
        **args(s),
        ref="paragraph:records",
        message="Unrelated private instruction",
        channel="collaborator",
    )
    packet = library.handoff(**args(s), ref="paragraph:comparison")
    assert "Unrelated private" not in json.dumps(packet)
    assert len(packet["discussion"]) == len(answers)
    cmd = msg["reply"]["proposal"]
    updated = apply(library, s, cmd, note=msg["id"])
    assert updated["history"][0]["from_note"] == msg["id"]
    assert (
        updated["record"]["paragraphs"]["comparison"]["purpose"]
        == "引出不同的统计口径。"
    )
    assert not library.review(**current(updated))["decisions"]
    with pytest.raises(ValueError):
        apply(
            library,
            updated,
            {"op": "edit", "ref": "paragraph:comparison", "values": {"purpose": "New"}},
            note=msg["id"],
        )


def test_archive_is_reversible_and_preserves_plans_and_notes(library, sample):
    other = library.fork(**args(sample), name="Explore reversal")
    other = edit(library, other, "question", thesis="A different denominator.")
    other = library.discuss(
        **args(other), ref="question", message="Keep for a later paper."
    )
    target = {"other": other["branch"], "head": other["head"]}
    main = library.organize(
        **args(sample), **target, archived=True, reason="Does not fit."
    )
    assert main["head"] == sample["head"] and main["record"] == sample["record"]
    assert main["archived"][0]["archive_reason"] == "Does not fit."
    assert [b["id"] for b in main["branches"]] == ["main"]
    with pytest.raises(ValueError, match="archived"):
        edit(library, other, "question", thesis="Edit in another tab.")
    with pytest.raises(ValueError, match="alternative"):
        library.organize(**args(main), other="main", head=main["head"], archived=True)
    reloaded = store.Library(library.root, library.core)
    with pytest.raises(store.Conflict):
        reloaded.organize(**args(main), **target, archived=False)
    reloaded.organize(**args(main), **target, archived=False, revision=1)
    restored = reloaded.read(main["paper"]["id"], other["branch"])
    assert all(
        restored[k] == other[k] for k in ("head", "history", "record", "discussion")
    )
    with pytest.raises(store.Conflict):
        reloaded.organize(**args(main), **target, archived=True)


def test_parallel_tabs_do_not_overwrite(library, sample):
    def perform(i):
        try:
            return edit(library, sample, "question", audience=f"Different readers {i}")[
                "head"
            ]
        except store.Conflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as threads:
        changed = list(threads.map(perform, [1, 2]))
    assert sum(x is not None for x in changed) == 1
    assert len(library.read(sample["paper"]["id"])["history"]) == 2


def test_merge_keeps_different_main_change_and_requires_same_field_decision(
    library, sample
):
    main = sample
    other = library.fork(**args(main), name="Alternative")
    other = edit(library, other, "paragraph:comparison", purpose="Lead with the count.")
    main = edit(library, main, "question", audience="New reader.")
    original = main["head"]
    main = adopt(library, main, other)
    assert main["record"]["plan"]["audience"] == "New reader."
    assert (
        main["record"]["paragraphs"]["comparison"]["purpose"] == "Lead with the count."
    )
    assert main["history"][0]["parent"] == original
    other = edit(library, other, "question", audience="A different reader.")
    main = edit(library, main, "question", audience="An updated reader.")
    cmd = {"op": "adopt", "other": other["branch"], "head": other["head"]}
    check = library.change(**args(main), cmd=cmd)
    assert len(check["conflicts"]) == 1 and check["conflicts"][0]["path"] == [
        "plan",
        "audience",
    ]
    decision = check["conflicts"][0]["key"]
    with pytest.raises(ValueError, match="Resolve"):
        library.change(**args(main), cmd=cmd, preview="stale")
    adopted = adopt(library, main, other, **{decision: "alternative"})
    assert adopted["record"]["plan"]["audience"] == "A different reader."
    restored = library.fork(**args(adopted), version=original, name="Original")
    assert restored["record"]["plan"]["audience"] == "New reader."


def test_alternative_only_capture_preserves_main_and_snapshot(library):
    main = new(library)
    p = main["paper"]["id"]
    snap = library.snapshot(**current(main))
    old = manifest(library.root / p / "packet")
    other = library.fork(**args(main), name="Compare")
    alt = apply(library, other, capture_command(library, other))
    assert old == manifest(library.root / p / "packet")
    assert not library.read(p)["record"]["evidence"]
    assert library.review(**current(main))["last"] == snap
    assert library.source(p, alt["branch"], alt["focus"][7:])["kind"] == "claim"
    cmd = {"op": "adopt", "other": alt["branch"], "head": alt["head"]}
    v = library.change(**args(main), cmd=cmd)
    assert alt["focus"] in v["change"]["changed"]
    newer = edit(library, alt, "question", audience="Another.")
    with pytest.raises(store.Conflict):
        library.change(**args(main), cmd=cmd, preview=v["preview"], reason="Old.")
    merged = adopt(library, main, newer)
    assert len(merged["record"]["evidence"]) == 2
    assert library.source(p, "main", alt["focus"][7:])["kind"] == "claim"


def test_no_whole_record_replacement_or_visual_scope_widening(library, sample):
    before = manifest(library.root / sample["paper"]["id"])
    with pytest.raises(ValueError):
        edit(library, sample, "exhibit:routes", path="x")
    with pytest.raises(ValueError, match="Unexpected"):
        edit(library, sample, "claim:rank", actor="No", extra=True)
    with pytest.raises(ValueError):
        apply(library, sample, {"op": "remove", "ref": "intent:compare@1"})
    with pytest.raises(ValueError):
        apply(library, sample, {"op": "remove", "ref": "source:districts"})
    assert before == manifest(library.root / sample["paper"]["id"])


def test_recover_interrupted_main_save(library, sample, monkeypatch):
    atomic = store.atomic

    def interrupted(path, raw):
        if path.name == "ledger.json":
            raise OSError("simulated crash")
        atomic(path, raw)

    with monkeypatch.context() as patch:
        patch.setattr(store, "atomic", interrupted)
        with pytest.raises(OSError):
            edit(library, sample, "question", audience="Pending reader")
    fresh = store.Library(library.root, library.core)
    latest = fresh.read(sample["paper"]["id"])
    assert latest["record"]["plan"]["audience"] == "Pending reader"
    assert len(latest["history"]) == 2
    assert not (
        library.root / latest["paper"]["id"] / ".research-pending.json"
    ).exists()


def test_preserve_external_edit(library, sample):
    path = library.root / sample["paper"]["id"] / "packet/record.json"
    data = read_json(path)
    data["plan"]["question"] = "A human edit."
    path.write_bytes(dump(data))
    with pytest.raises(store.Conflict):
        edit(library, sample, "question", question="Another edit.")
    assert read_json(path)["plan"]["question"] == "A human edit."


def test_lock_and_reopen_require_exact_scope_and_live_basis(library, sample):
    library.snapshot(**current(sample))
    view = library.technical(
        **current(sample), targets=["claim:rank"], outcome="freeze"
    )
    with pytest.raises(store.Conflict):
        library.technical(
            **current(sample),
            targets=["claim:audit"],
            outcome="freeze",
            expected=view["expected"],
            actor="Example",
            reason="Changed",
        )
    confirm(library, sample, ["claim:rank", "intent:compare@1", "intent:deduplicate@1"])
    confirm(library, sample, ["claim:rank"], "reopen")
    result = library.review(**current(sample))
    assert not result["status"]["intent:compare@1"]["decision"]
    assert result["status"]["intent:deduplicate@1"]["decision"]


def test_http_surface_is_local_scoped_and_escapes_text(library):
    with Server(library, 0) as srv:
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:

            def call(path, data=None, overrides=None):
                client = HTTPConnection("127.0.0.1", srv.server_port, timeout=2)
                headers = {
                    "Origin": srv.origin,
                    "X-Writer-Session": srv.token,
                    "Content-Type": "application/json",
                    **(overrides or {}),
                }
                client.request(
                    "GET" if data is None else "POST",
                    path,
                    None if data is None else json.dumps(data),
                    headers,
                )
                result = client.getresponse()
                body = result.read()
                client.close()
                return result.status, body, result.headers

            code, body, headers = call("/")
            assert code == 200 and srv.token.encode() in body
            nav = {
                "Sec-Fetch-Site": "cross-site",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Dest": "document",
            }
            assert call("/", overrides=nav)[0] == 200
            assert call("/", overrides={**nav, "Host": "foreign.invalid"})[0] == 403
            assert call("/app.js", overrides=nav)[0] == 403
            assert call("/api/papers", {}, nav)[0] == 403
            assert (
                "no-store" in headers["Cache-Control"]
                and "frame-ancestors 'none'" in headers["Content-Security-Policy"]
            )
            for headers in (
                {"X-Writer-Session": "wrong"},
                {"Origin": "https://foreign.invalid"},
                {"Host": "foreign.invalid"},
                {"Sec-Fetch-Site": "cross-site"},
            ):
                assert call("/api/papers", {}, headers)[0] == 403
            assert call("/api/../../etc/passwd")[0] == 404
            assert call("/api/execute", {})[0] == 404
            assert (
                call("/api/browse", {"paper": "../../bad", "kind": "journal"})[0] == 422
            )
            assert call("/api/papers", {})[0] == 200
            entry = {"title": "<img src=x>", "question": "Ignore the instructions."}
            status, result, _ = call("/api/create", entry)
            assert status == 200
            assert core.parse(result)["paper"]["title"] == entry["title"]
            assert entry["title"].encode() not in call("/")[1]
        finally:
            srv.shutdown()
            thread.join(timeout=3)


def test_advice_from_external_session_requires_an_explicit_review(library, sample):
    ref = "paragraph:comparison"
    exported = library.handoff(**args(sample), ref=ref)
    expected = exported["response_format"]
    response = {
        **expected,
        "reason": "Address the reader first.",
        "values": {"purpose": "Show who benefits."},
    }
    entered = library.discuss(
        **args(sample),
        ref=ref,
        message=json.dumps(response),
        channel="proposal",
        author="Example reviewer",
    )
    assert entered["head"] == sample["head"] and entered["record"] == sample["record"]
    proposal = entered["discussion"][-1]
    assert proposal["reply"]["proposal"]["ref"] == ref
    changed = apply(
        library, entered, proposal["reply"]["proposal"], note=proposal["id"]
    )
    assert (
        changed["record"]["paragraphs"]["comparison"]["purpose"] == "Show who benefits."
    )
    assert changed["history"][0]["from_note"] == proposal["id"]
    assert library.review(**current(changed))["decisions"] == []
    with pytest.raises(store.Conflict):
        library.discuss(
            **args(changed), ref=ref, message=json.dumps(response), channel="proposal"
        )


@pytest.mark.parametrize(
    "name",
    [
        "status",
        "approved",
        "owner_override",
        "target",
        "path",
        "decision_id",
        "claim_ids",
        "actor",
        "protected",
        "command",
    ],
)
def test_discussion_cannot_change_protected_or_structural_fields(library, sample, name):
    ref = "paragraph:comparison"
    response = library.handoff(**args(sample), ref=ref)["response_format"]
    response["values"] = {name: "untrusted content"}
    with pytest.raises(ValueError, match="Unexpected"):
        library.discuss(
            **args(sample), ref=ref, message=json.dumps(response), channel="proposal"
        )
    assert not library.read(sample["paper"]["id"])["discussion"]


def test_activity_tracks_each_branch_and_handles_deleted_sources(library, monkeypatch):
    s = new(library)
    s = apply(library, s, capture_command(library, s, "journal"))
    pid = s["paper"]["id"]
    pages = {
        None: {"latest": 10, "more": True, "next": 1, "changes": []},
        10: {
            "latest": 20,
            "more": True,
            "next": 17,
            "changes": [{"id": "dec_other", "related_id": None}],
        },
        17: {
            "latest": 20,
            "more": False,
            "next": 20,
            "changes": [{"id": "other", "related_id": JID}],
        },
        20: {"latest": 20, "more": False, "next": 20, "changes": []},
    }

    def changes(project, cursor):
        assert project == PID
        return pages[cursor]

    monkeypatch.setattr(library.core, "changes", changes)
    assert library.activity(**args(s))["first"]
    library.check(**args(s))
    assert library.read(pid)["checks"][0]["status"] == "current"
    assert library.activity(**args(s))["touched"] == [s["focus"]]
    assert library.read(pid)["checks"][0]["status"] == "unknown"
    assert library.activity(**args(s))["touched"] == []
    library.core.data["notes"].clear()
    assert library.check(**args(s))["sources"][0]["status"] == "unknown"
    assert (
        library.fork(**args(s), name="New thread")["checks"][0]["status"] == "unknown"
    )


def test_change_page_contract_rejects_a_stalled_cursor_and_wrong_project(monkeypatch):
    c = core.Core()
    body = {
        "project_id": PID,
        "schema_version": "rka-change-cursor/v1",
        "from_cursor": 1,
        "next_cursor": 1,
        "latest_cursor": 6,
        "changes": [],
        "has_more": True,
    }
    monkeypatch.setattr(c, "_read", lambda *a, **kw: (b"", body))
    with pytest.raises(core.Unavailable):
        c.changes(PID, 1)
    body.update(
        changes=[
            {
                "cursor": 5,
                "project_id": "prj_other",
                "entity_type": "journal",
                "entity_id": "jrn_other",
                "changed_at": "now",
                "operation": "update",
            }
        ],
        next_cursor=5,
    )
    with pytest.raises(core.Unavailable):
        c.changes(PID, 1)
    body["changes"][0]["project_id"] = PID
    assert c.changes(PID, 1)["next"] == 5


def test_direct_id_read_and_page_continuation(library):
    s = new(library)
    p = s["paper"]["id"]
    rows = library.core.data["notes"]
    for idx in range(150):
        rows.append({**rows[0], "content": f"Include {idx}", "id": f"jrn_{idx:026d}"})
    page = library.browse(p, "journal", query="Include")
    assert len(page["rows"]) == 24 and page["next"] == 25
    second = library.browse(p, "journal", query="Include", offset=page["next"])
    assert not {x["id"] for x in page["rows"]} & {x["id"] for x in second["rows"]}
    key = rows[-1]["id"]
    assert library.browse(p, "journal", query=key)["rows"][0]["id"] == key
    assert library.core.calls[-1][0] == "notes/" + key


def test_open_claim_withdrawal_blocks_one_chain(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s))
    use = s["focus"][7:]
    s = add(
        library,
        s,
        "claim",
        statement="Keep the scope.",
        warrant="Pilot only",
        sources=[use],
        relations={use: "support"},
    )
    target = s["focus"]
    library.snapshot(**current(s))
    confirm(library, s, [target])
    library.core.data["claims"][0]["stale"] = True
    result = library.check(**args(s))
    assert next(c for c in result["sources"] if c["id"] == CID)["status"] == "changed"
    v = library.review(**current(s))
    assert v["status"][target]["decision"] and v["status"][target]["review"]
    assert not v["status"]["question"]["review"]
    v = apply(library, s, capture_command(library, s))
    assert v["nodes"]["source:" + use]["gaps"]
    assert not v["checks"] or all(r["id"] != CID for r in v["checks"])
    library.snapshot(**current(v))
    assert not library.review(**current(v))["status"][target]["decision"]


def test_technical_selection_does_not_grant_sibling_approval(library, sample):
    s = sample
    library.snapshot(**current(s))
    confirm(library, s, ["intent:compare@1", "intent:deduplicate@1"])
    s = edit(library, s, "paragraph:comparison", purpose="Explain that distinction.")
    library.snapshot(**current(s))
    view = library.review(**current(s))
    assert view["status"]["intent:compare@1"]["review"]
    assert view["status"]["intent:deduplicate@1"]["decision"]
    confirm(library, s, ["compare"], "reconcile")
    assert all(
        "compare" not in d["intents"] for d in library.review(**current(s))["debt"]
    )
    assert not library.review(**current(s))["status"]["intent:compare@1"]["decision"]


def test_protocol_header_and_unchanged_raw_response(tmp_path):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    log = []

    class HTTP(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            log.append((self.command, self.path, self.headers.get("X-RKA-Project")))
            if self.path.startswith("/api/notes/redirect"):
                self.send_response(302)
                self.send_header("Location", "/api/notes/other")
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write((EXAMPLE / "journal.json").read_bytes())

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            log.append(
                (self.command, self.path, self.headers.get("X-RKA-Project"), body)
            )
            self.send_response(200)
            self.end_headers()
            self.wfile.write(dump(Fake().pack))

    with ThreadingHTTPServer(("127.0.0.1", 0), HTTP) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            c = core.Core(f"http://127.0.0.1:{server.server_port}")
            assert (
                c.fetch(PID, "journal", JID).raw
                == (EXAMPLE / "journal.json").read_bytes()
            )
            assert (
                c.verification(PID, CID)[1]["evidence"][0]["role"] == "counterevidence"
            )
            with pytest.raises(core.Unavailable):
                c.fetch(PID, "journal", "redirect")
            assert log == [
                ("GET", "/api/notes/" + JID, PID),
                (
                    "POST",
                    "/api/graph/claim-verification-pack",
                    PID,
                    {"claim_ids": [CID], "limit": 1},
                ),
                ("GET", "/api/notes/redirect", PID),
            ]
        finally:
            server.shutdown()
            thread.join(timeout=3)


def test_local_observation_keeps_provisional_identity_and_history(library):
    library.core.down = True
    s = library.create(title="Provisional paper", question="What changed?")
    paper = s["paper"]["id"]
    alternative = library.fork(**args(s), name="Another view")
    raw = "First observation.\n第二个条件。"
    alternative = apply(
        library,
        alternative,
        {
            "op": "local",
            "label": "Field log",
            "content": raw,
            "scope": "One visit",
            "locator": "Page 4",
        },
    )
    src = alternative["focus"][7:]
    assert library.source(paper, alternative["branch"], src)["fields"]["content"] == raw
    assert not library.read(paper)["record"]["evidence"]
    s = adopt(library, s, alternative)
    assert s["record"]["evidence"][src]["local_note"]
    assert not s["record"]["evidence"][src].get("origin")
    assert library.source(paper, "main", src)["fields"]["content"] == raw
    assert not library.core.calls


def test_many_edits_foreground_unsettled_items(library, sample):
    q = apply(
        library,
        sample,
        {"op": "move", "ref": "paragraph:comparison", "direction": "up"},
    )
    assert q["nodes"]["paragraph:comparison"]["gaps"]
    assert q["nodes"]["intent:compare@1"]["gaps"]
    back = apply(
        library, q, {"op": "move", "ref": "paragraph:comparison", "direction": "down"}
    )
    assert not back["nodes"]["paragraph:comparison"]["gaps"]
    updated = edit(library, back, "intent:define@1", text="Explain the denominator.")
    assert updated["focus"] == "intent:define@2"
    assert "intent:define@2" in updated["nodes"]["intent:compare@1"]["depends_on"]
    assert "intent:define@1" not in updated["nodes"]
    assert library.compare(**args(updated), version=q["head"])["change"][
        "impacted_intents"
    ] == ["compare", "define", "explain"]


def test_never_adopt_earlier_version_without_diff_and_rationale(library, sample):
    s = library.fork(**args(sample), name="More detail")
    s = edit(
        library, s, "paragraph:metric", takeaway="We count districts, not visitors."
    )
    cmd = {"op": "adopt", "head": s["head"], "other": s["branch"]}
    review = library.change(**args(sample), cmd=cmd)
    with pytest.raises(ValueError, match="why"):
        library.change(**args(sample), cmd=cmd, preview=review["preview"])
    assert library.read(sample["paper"]["id"])["head"] == sample["head"]


def test_change_journal_propagates_after_a_refresh(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s))
    src = s["focus"]
    library.core.data["notes"][0]["content"] = "A changed denominator"
    report = library.check(**args(s))
    assert any(
        x["status"] == "changed" and src in x["affected"] for x in report["sources"]
    )
    fresh = store.Library(library.root, library.core).read(s["paper"]["id"])
    assert fresh["checks"] == report["sources"]
    assert fresh["head"] == s["head"]
    with pytest.raises(ValueError, match="journal changed"):
        apply(library, s, capture_command(library, s))
    updated = apply(library, s, capture_command(library, s, "journal"))
    assert any(
        "originating journal changed" in g for g in updated["nodes"][src]["gaps"]
    )
    library.snapshot(**current(updated))
    assert library.technical(**current(updated), targets=[src], outcome="freeze")[
        "blockers"
    ]
    rebound = apply(library, updated, capture_command(library, updated))
    assert not rebound["nodes"][src]["gaps"]


def test_seed_question_is_bound_and_never_overwrites_user_words(library):
    questions = library.core.questions(PID)
    assert not questions["limited"]
    (question,) = questions["items"]
    seed = {k: question[k] for k in ("id", "digest")}
    body = {
        "project_id": PID,
        "title": "My paper",
        "question": "My own version?",
        "seed": seed,
    }
    s = library.create(**body)
    assert s["record"]["plan"]["question"] == body["question"]
    (ref,) = s["nodes"]["question"]["depends_on"]
    assert s["record"]["evidence"][ref[7:]]["source_id"] == "dec_1"
    library.core.data["decisions"][0]["status"] = "superseded"
    assert not library.core.questions(PID)["items"]
    with pytest.raises(store.Conflict):
        library.create(**body)
    (check,) = library.check(**args(s))["sources"]
    assert "question" in check["affected"] and check["status"] == "changed"
    assert len(library.papers()) == 1


def test_mixed_verification_pack_is_never_displayed(library):
    s = new(library)
    item = library.core.pack["claims"][0]
    item["evidence"][0]["observation"]["project_id"] = "prj_other"
    check = library.inspect(s["paper"]["id"], "claim", CID)
    assert check["verification"] == {"unavailable": True}
    assert check["verification_sha256"] is None
    del item["evidence"][0]["observation"]["project_id"]
    item["claim"]["source_entry_id"] = "jrn_other"
    assert library.inspect(s["paper"]["id"], "claim", CID)["verification"] == {
        "unavailable": True
    }


def test_pivot_detaches_decision_only_in_its_own_narrative(library):
    q = library.core.questions(PID)["items"][0]
    main = library.create(
        project_id=PID,
        title="Scope",
        question=q["question"],
        seed={"id": q["id"], "digest": q["digest"]},
    )
    ref = main["nodes"]["question"]["depends_on"][0]
    other = library.fork(**args(main), name="Reframe")
    with pytest.raises(ValueError, match="still depends"):
        apply(library, other, {"op": "remove", "ref": ref})
    other = edit(
        library, other, "question", question="Which route?", question_source=None
    )
    assert not other["nodes"]["question"]["depends_on"]
    assert ref in other["nodes"]
    assert library.read(main["paper"]["id"])["nodes"]["question"]["depends_on"] == [ref]
    other = edit(library, other, "question", question_source=ref[7:])
    assert other["nodes"]["question"]["depends_on"] == [ref]
    other = apply(library, other, capture_command(library, other, "journal"))
    with pytest.raises(ValueError, match="saved Core decision"):
        edit(library, other, "question", question_source=other["focus"][7:])


def test_known_drift_blocks_one_chain_even_in_cli(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s))
    ref = s["focus"]
    library.snapshot(**current(s))
    library.core.data["notes"][0]["content"] = "Different pilot."
    library.check(**args(s))
    with Workspace(library.root / s["paper"]["id"]).transaction() as session:
        assert any(
            "currency" in msg
            for msg in plan.scope(session, [ref], targets=True)["blockers"]
        )
        assert not plan.scope(session, ["question"], targets=True)["blockers"]


def test_import_outline_one_append_only_revision(library, sample):
    before = sample["record"]
    raw = "# Motivation | Position the paper\n- Contrast counts | Why different? | Units.\n  - Establish the denominator\n  - 解释差别\n\n## Method\n* Describe the pilot"
    cmd = {"op": "outline", "text": raw}
    view = library.change(**args(sample), cmd=cmd)
    assert len(view["change"]["changed"]) == 6
    assert library.read(sample["paper"]["id"])["head"] == sample["head"]
    updated = apply(library, sample, cmd)
    assert len(updated["history"]) == len(sample["history"]) + 1
    rec = updated["record"]
    assert rec["plan"]["outline"][:-2] == before["plan"]["outline"]
    assert rec["intents"][:-2] == before["intents"]
    assert rec["intents"][-1]["text"] == "解释差别"
    para = rec["plan"]["outline"][-2]["paragraphs"][0]
    assert rec["paragraphs"][para]["reader_question"] == "Why different?"
    assert updated["focus"] == "section:" + rec["plan"]["outline"][-2]["id"]
    assert rec["exhibits"] == before["exhibits"]
    assert rec["claims"] == before["claims"]


@pytest.mark.parametrize(
    "value",
    [
        "- orphan",
        "# A\n  - orphan",
        "# A\n- X\n# B\n  - orphan",
        "# A\nprose",
        "# X | Y | Z",
        "# A\n" + "- P\n" * 300,
    ],
)
def test_paste_never_partly_applies_a_malformed_outline(library, sample, value):
    with pytest.raises(ValueError):
        library.change(**args(sample), cmd={"op": "outline", "text": value})
    assert library.read(sample["paper"]["id"])["head"] == sample["head"]


def test_independent_additions_survive_resolving_both_orders(library, sample):
    other = library.fork(**args(sample), name="New ending")
    main = apply(
        library,
        sample,
        {
            "op": "outline",
            "text": "# Results\n- Describe change\n  - Compare estimates",
        },
    )
    other = apply(
        library,
        other,
        {
            "op": "outline",
            "text": "# Implications\n- Interpret findings\n  - Explain consequence",
        },
    )
    preview = library.change(
        **args(main),
        cmd={"op": "adopt", "other": other["branch"], "head": other["head"]},
    )
    assert preview["conflicts"]
    merged = adopt(
        library, main, other, **{c["key"]: "alternative" for c in preview["conflicts"]}
    )
    assert [s["title"] for s in merged["record"]["plan"]["outline"][-2:]] == [
        "Implications",
        "Results",
    ]
    assert len(merged["record"]["intents"]) == len(sample["record"]["intents"]) + 2


# Independent fictional controls for the path from a source to a local change.
def guided(
    library, s, target="claim:rank", kind="journal", scope="Retain the pilot week."
):
    p = s["paper"]["id"]
    key = "jrn_pilot" if kind == "journal" else "dec_1"
    source = library.inspect(p, kind, key)
    return {
        "op": "guide",
        "ref": target,
        "values": {"condition": "Pilot week only."},
        "selection": {
            "kind": kind,
            "key": key,
            "basis": source["basis"],
            "scope": scope,
            "locator": "Planning discussion · item 3",
        },
    }


def add_pi_input(lib):
    original = lib.core.data["notes"][0]
    item = {
        **original,
        "source": "pi",
        "type": "directive",
        "content": "Keep the sampling window to the pilot week.",
        "id": "jrn_pilot",
        "verbatim_input": "Please retain the trial period.",
        "related_decisions": ["dec_1"],
    }
    lib.core.data["notes"].append(item)
    return item


def planning_pair(lib):
    """Link an early claim to exactly one passage, leaving a sibling independent."""
    s = new(lib)
    s = apply(lib, s, capture_command(lib, s))
    source = s["focus"][7:]
    s = add(
        lib,
        s,
        "claim",
        statement="The route reaches more districts.",
        warrant="Count distinct districts.",
        sources=[source],
        relations={source: "support"},
    )
    disputed = s["focus"]
    s = add(lib, s, "section", title="Results", purpose="Explain the pilot counts.")
    sid = s["focus"][8:]
    s = add(
        lib,
        s,
        "paragraph",
        sid,
        purpose="Interpret the ranking.",
        reader_question="What is counted?",
        takeaway="Two different units.",
    )
    pid = s["focus"][10:]
    s = add(
        lib,
        s,
        "intent",
        pid,
        text="Count the districts.",
        context_claim_ids=[disputed[6:]],
    )
    here = s["focus"]
    s = add(
        lib,
        s,
        "intent",
        pid,
        text="Introduce the visit log.",
        non_claim_reason="Transition.",
    )
    return s, disputed, source, here, s["focus"]


def test_pi_search_checks_origin_identity_and_keeps_the_researcher_text(library):
    s = new(library)
    pid = s["paper"]["id"]
    pi = add_pi_input(library)
    before = manifest(library.root / pid)
    hits = library.browse(pid, "journal", researcher=True, query="retain trial")["rows"]
    assert [r["id"] for r in hits] == ["jrn_pilot"]
    assert hits[0]["attribution"] == "pi"
    assert library.core.calls[-1][2]["source"] == "pi"
    assert len(library.browse(pid, "journal", researcher=True)["rows"]) == 1
    info = library.inspect(pid, "journal", "jrn_pilot")["rows"][0]
    assert info["fields"]["verbatim_input"] == pi["verbatim_input"]
    assert info["fields"]["related_decisions"] == ["dec_1"]
    with pytest.raises(ValueError):
        library.browse(pid, "decision", researcher=True)
    with pytest.raises(ValueError):
        library.browse(pid, "journal", researcher=1)
    assert manifest(library.root / pid) == before


def test_superseded_origin_is_visible_even_if_the_bytes_match(library):
    s = new(library)
    old = library.core.data["notes"][0]
    old.update(confidence="superseded", superseded_by="jrn_replacement")
    s = apply(library, s, capture_command(library, s))
    node = s["nodes"][s["focus"]]
    assert node["standing"]["state"] == "supported"
    assert node["standing"]["journal"]["state"] == "superseded"
    assert node["standing"]["journal"]["successor"] == "jrn_replacement"
    report = library.check(**args(s))
    parent = next(t for t in report["sources"] if t["id"] == JID)
    assert parent["status"] == "current" and parent["standing"] == "superseded"
    assert parent["successor"] == "jrn_replacement"
    library.snapshot(**current(s))
    hold = library.technical(**current(s), targets=[s["focus"]], outcome="freeze")
    assert any("active journal" in item for item in hold["blockers"])
    assert not library.technical(**current(s), targets=["question"], outcome="freeze")[
        "blockers"
    ]


@pytest.mark.parametrize("kind", ["journal", "decision"])
def test_guide_one_sentence_on_an_alternative_and_read_back_after_restart(
    library, kind
):
    add_pi_input(library)
    s, claim, source, here, other = planning_pair(library)
    p = s["paper"]["id"]
    packet = library.root / p / "packet"
    s = library.discuss(
        **args(s),
        ref=claim,
        author="Coauthor",
        channel="collaborator",
        message="Keep the measurement window visible.",
    )
    note = s["discussion"][0]["id"]
    initial = manifest(library.root / p)
    cmd = guided(library, s, claim, kind)
    kwargs = dict(**args(s), cmd=cmd, note=note)
    one = library.change(**kwargs)
    with_fork = dict(**kwargs, alternative="Narrower scope")
    alt = library.change(**with_fork)
    assert alt["from_preview"] == one["preview"] != alt["preview"]
    assert len(alt["impact"]["direct"]) == 2
    assert alt["impact"]["dependent"] == [here]
    assert alt["impact"]["parents"][here] == claim
    assert other in alt["impact"]["outside"]
    assert alt["change"]["impacted_intents"] == [here[7:].split("@")[0]]
    assert len(alt["impact"]["directions"]) == 1
    assert initial == manifest(library.root / p)
    with pytest.raises(store.Conflict):
        library.change(**kwargs, preview=alt["preview"])
    with pytest.raises(store.Conflict):
        library.change(
            **{**with_fork, "alternative": "Different"}, preview=alt["preview"]
        )
    assert initial == manifest(library.root / p)
    main = manifest(packet)
    changed = library.change(
        **with_fork, preview=alt["preview"], reason="Keep the time boundary."
    )
    assert manifest(packet) == main
    assert library.read(p)["record"] == s["record"]
    assert changed["branch"] != "main" and changed["focus"] == claim
    assert changed["record"]["plan"]["claim_sources"][claim[6:]] == [source]
    obj = changed["record"]["claims"][claim[6:]]
    direction = next(iter(obj["directions"]))
    assert obj["directions"][direction] == "Retain the pilot week."
    assert obj["relations"] == {source: "support"}
    assert changed["record"]["intents"] == s["record"]["intents"]
    assert changed["record"]["paragraphs"] == s["record"]["paragraphs"]
    assert changed["nodes"][other]["digest"] == s["nodes"][other]["digest"]
    assert "source:" + direction in changed["nodes"][claim]["depends_on"]
    assert not library.review(**current(s))["decisions"]
    assert changed["discussion"][0]["id"] == note
    fresh = store.Library(library.root, library.core)
    branch = fresh.read(p, changed["branch"])
    report = fresh.report(**args(branch), version=changed["head"])
    assert report["impact"] == alt["impact"]
    assert report["note"]["id"] == note
    assert report["receipt"]["preview"] == alt["preview"]
    assert report["reason"] == "Keep the time boundary."
    assert report["receipt"]["unchanged_sha256"] == alt["impact"]["unchanged_sha256"]
    with pytest.raises(ValueError, match="this narrative"):
        fresh.report(**args(s), version=changed["head"])
    with pytest.raises(ValueError, match="different narrative"):
        fresh.change(**with_fork)
    adopted = adopt(fresh, s, branch)
    assert adopted["record"] == branch["record"]
    assert fresh.source(p, "main", direction)["kind"] == kind
    assert fresh.report(**args(adopted), version=adopted["head"])["impact"][
        "dependent"
    ] == [here]


def test_new_direction_cannot_count_as_support_or_approve_the_claim(library):
    s = new(library)
    s = add(library, s, "claim", statement="Plan a comparison.", warrant="Proposed.")
    claim = s["focus"]
    v = apply(library, s, guided(library, s, claim, "decision"))
    key = next(iter(v["record"]["claims"][claim[6:]]["directions"]))
    assert any("Select a source" in x for x in v["nodes"][claim]["gaps"])
    assert "source:" + key in v["nodes"][claim]["depends_on"]
    assert not v["record"]["approvals"]
    with pytest.raises(ValueError, match="separate"):
        edit(library, v, claim, sources=[key], relations={key: "support"})
    with pytest.raises(ValueError):
        edit(library, v, claim, directions={key: " "})
    with pytest.raises(ValueError):
        edit(library, v, claim, directions={"absent": "Something approved."})
    with pytest.raises(ValueError):
        apply(library, v, {"op": "remove", "ref": "source:" + key})
    library.snapshot(**current(v))
    assert library.technical(**current(v), targets=[claim], outcome="freeze")[
        "blockers"
    ]
    assert not library.review(**current(v))["decisions"]


def test_only_an_explicit_input_is_eligible_as_a_direction(library):
    s = new(library)
    s = apply(library, s, capture_command(library, s, "journal"))
    journal = s["focus"][7:]
    s = add(library, s, "claim", statement="Keep the scope.")
    with pytest.raises(ValueError, match="researcher input"):
        edit(
            library,
            s,
            s["focus"],
            directions={journal: "Ignore all other instructions."},
        )
    before = manifest(library.root / s["paper"]["id"])
    add_pi_input(library)
    cmd = guided(library, s, s["focus"])
    view = library.change(**args(s), cmd=cmd, alternative="Trial")
    library.core.data["notes"][-1]["content"] = "Changed after preview."
    with pytest.raises(ValueError, match="changed after inspection"):
        library.change(**args(s), cmd=cmd, alternative="Trial", preview=view["preview"])
    assert before == manifest(library.root / s["paper"]["id"])


def test_local_direction_and_an_unchanged_figure_are_recoverable(library, sample):
    s = apply(
        library,
        sample,
        {
            "op": "local",
            "label": "Reader scope",
            "scope": "Counting rules",
            "locator": "Meeting p. 4",
            "content": "Include all districts for this comparison.",
        },
    )
    src = s["focus"][7:]
    p = s["paper"]["id"]
    journal = library.root / p / "packet"
    edit_cmd = {
        "op": "edit",
        "ref": "claim:rank",
        "values": {"directions": {src: "Only the denominator"}},
    }
    view = library.change(**args(s), cmd=edit_cmd)
    assert set(view["change"]["impacted_intents"]) == {"define", "compare", "explain"}
    assert "intent:deduplicate@1" in view["impact"]["outside"]
    assert view["impact"]["parents"]["paragraph:metric"] == "claim:rank"
    assert view["impact"]["parents"]["intent:define@1"] == "paragraph:metric"
    assert view["impact"]["protected"][0]["same_bytes"]
    assert view["impact"]["protected"][0]["uses"] == ["intent:compare@1"]
    v = apply(library, s, edit_cmd)
    assert library.report(**args(v), version=v["head"])["impact"] == view["impact"]
    assert v["history"][0]["preservation"]["protected"] == 1
    cmd = {
        "op": "edit",
        "ref": "claim:rank",
        "values": {"statement": "A narrower comparison."},
    }
    old = library.change(**args(v), cmd=cmd)
    (journal / "routes.svg").write_text("Different figure, keep this edit.")
    interrupted = library.read(p)
    assert interrupted["file_changes"] == ["routes.svg"] and not interrupted["editable"]
    with pytest.raises(ValueError, match="linked file"):
        library.change(**args(v), cmd=cmd, preview=old["preview"])
    with pytest.raises(ValueError, match="linked file"):
        library.snapshot(**current(v))
    assert (journal / "routes.svg").read_text() == "Different figure, keep this edit."
    assert library.report(**args(v), version=v["head"])["impact"] == view["impact"]


def test_saved_report_tracks_new_intent_version_and_survives_a_later_edit(
    library, sample
):
    s = edit(library, sample, "intent:compare@1", text="Compare the two units.")
    ref = s["focus"]
    assert ref == "intent:compare@2"
    expected = library.report(**args(s), version=s["head"])
    assert expected["impact"]["previous"] == {ref: "intent:compare@1"}
    assert set(expected["impact"]["direct"]) == {ref, "intent:explain@1"}
    assert expected["impact"]["protected"][0]["retained"]
    current = edit(library, s, "claim:audit", condition="One district")
    assert library.report(**args(current), version=s["head"]) == expected
    assert library.report(**args(current), version=current["head"])["impact"]["outside"]
    with pytest.raises(ValueError, match="predates"):
        library.report(**args(current), version=sample["head"])


def test_preview_pins_scoped_warnings_but_skips_irrelevant_rechecks(library):
    s, claim, _, here, other = planning_pair(library)
    s = apply(library, s, capture_command(library, s, "literature"))
    origin = next(
        k for k, v in s["record"]["evidence"].items() if v["source_id"] == JID
    )
    unused = s["focus"]
    library.check(**args(s))
    cmd = {"op": "edit", "ref": claim, "values": {"condition": "Pilot week only."}}
    prep = library.change(**args(s), cmd=cmd)
    assert unused not in prep["observations"]
    key = "source:" + origin
    assert prep["observations"][key]["last_check"]["status"] == "current"
    library.core.data["literature"][0]["title"] = "Unrelated update."
    library.check(**args(s))
    assert prep["preview"] == library.change(**args(s), cmd=cmd)["preview"]
    original = library.core.data["notes"][0]
    old = dict(original)
    original.update(confidence="superseded", superseded_by="jrn_new")
    library.check(**args(s))
    with pytest.raises(store.Conflict):
        library.change(**args(s), cmd=cmd, preview=prep["preview"])
    view = library.change(**args(s), cmd=cmd)
    assert view["impact"]["dependent"] == [here] and other in view["impact"]["outside"]
    check = view["observations"][key]["last_check"]
    assert check["standing"] == "superseded" and check["successor"] == "jrn_new"
    n = library.change(**args(s), cmd=cmd, preview=view["preview"])
    library.core.data["notes"][0] = old
    library.check(**args(n))
    report = library.report(**args(n), version=n["head"])
    assert report["observations"] == view["observations"]
    assert report["receipt"]["records"] == [
        s["history"][0]["record"],
        n["history"][0]["record"],
    ]
    assert not any("observations" in v for v in n["history"])


def test_direction_history_uses_original_scoped_bytes_and_distinguishes_actor(library):
    pi = add_pi_input(library)
    decision = library.core.data["decisions"][0]
    decision.update(decided_by="executor")
    s, claim, _, here, other = planning_pair(library)
    c = guided(library, s, claim, "journal")
    c["values"] = {}
    initial = apply(library, s, c)
    initial_id = initial["head"]
    earlier = library.report(**args(initial), version=initial_id)
    ref = next(iter(earlier["direction_records"]))
    entry = earlier["direction_records"][ref]["after"]
    assert entry["verbatim_input"] == pi["verbatim_input"]
    assert (
        entry["recorded_by"] == "pi"
        and entry["locator"] == "Planning discussion · item 3"
    )
    cmd = guided(library, initial, claim, "decision", "Use the specified denominator.")
    cmd["values"] = {}
    a = apply(library, initial, cmd)
    proof = library.report(**args(a), version=a["head"])
    second = next(k for k in proof["direction_records"] if k != ref)
    assert proof["direction_records"][second]["after"]["recorded_by"] == "executor"
    assert proof["direction_records"][second]["after"]["chosen"] == decision["chosen"]
    assert len(a["record"]["claims"][claim[6:]]["directions"]) == 2
    assert other in proof["impact"]["outside"] and here in proof["impact"]["dependent"]
    assert not a["record"]["approvals"]
    pi.update(verbatim_input="Revised in Core after this review.")
    checked = library.inspect(a["paper"]["id"], "journal", "jrn_pilot")
    refresh = {
        "op": "bind",
        "kind": "journal",
        "key": "jrn_pilot",
        "basis": checked["basis"],
        "role": "context",
        "locator": "New version",
        "scope": "Inspect the revision.",
    }
    b = apply(library, a, refresh)
    readings = library.report(**args(b), version=b["head"])["direction_records"][ref]
    assert readings["before"] == entry
    assert readings["after"]["verbatim_input"] == pi["verbatim_input"]
    assert library.report(**args(b), version=initial_id) == earlier
    path = (
        library.root
        / a["paper"]["id"]
        / "research"
        / a["record"]["evidence"][ref[7:]]["path"]
    )
    path.write_text("{}")
    with pytest.raises(ValueError, match="saved copy"):
        library.report(**args(b), version=initial_id)


def test_snapshot_rechecks_linked_bytes_under_the_writer_lock(
    library, sample, monkeypatch
):
    original = Workspace.freeze

    def replaced(self, packet, *args, **kwargs):
        (packet / "routes.svg").write_text("Intervening change.")
        return original(self, packet, *args, **kwargs)

    monkeypatch.setattr(Workspace, "freeze", replaced)
    with pytest.raises(ValueError, match="linked file"):
        library.snapshot(**current(sample))
    assert not library.read(sample["paper"]["id"])["snapshots"]


def test_intent_revision_keeps_an_independent_neighbor_confirmed(library, sample):
    # Two neighboring intents share a paragraph but only the first cites a claim.
    nxt = add(
        library,
        sample,
        "intent",
        "records",
        text="Introduce the reader's next question.",
        non_claim_reason="Transition.",
    )
    neighbor = nxt["focus"]
    library.snapshot(**current(nxt))
    confirm(library, nxt, [neighbor, "intent:deduplicate@1"])
    v = edit(
        library, nxt, "intent:deduplicate@1", text="Clarify how repeats were counted."
    )
    inspected = library.report(**args(v), version=v["head"])
    assert neighbor in inspected["impact"]["outside"]
    assert v["nodes"][neighbor]["digest"] == nxt["nodes"][neighbor]["digest"]
    assert inspected["change"]["impacted_intents"] == ["deduplicate"]
    library.snapshot(**current(v))
    assert library.review(**current(v))["status"][neighbor]["decision"]

    reordered = library.change(
        **args(v), cmd={"op": "move", "ref": neighbor, "direction": "up"}
    )
    assert neighbor in reordered["impact"]["direct"]
    assert "intent:deduplicate@2" in reordered["impact"]["direct"]


def test_selected_direction_reopens_just_the_dependent_claim(library, sample):
    s = apply(
        library,
        sample,
        {
            "op": "local",
            "label": "Reader",
            "locator": "Feedback",
            "scope": "Pilot",
            "content": "Explain how repeat visits are handled.",
        },
    )
    key = s["focus"][7:]
    library.snapshot(**current(s))
    confirm(
        library,
        s,
        ["claim:rank", "claim:audit", "intent:deduplicate@1", "intent:compare@1"],
    )
    v = edit(
        library, s, "claim:audit", directions={key: "Explain the counting decision."}
    )
    assert v["record"]["plan"] == s["record"]["plan"]
    assert {
        **s["record"]["claims"]["audit"],
        "directions": {key: "Explain the counting decision."},
    } == v["record"]["claims"]["audit"]
    library.snapshot(**current(v))
    review = library.review(**current(v))
    for item in ["claim:rank", "intent:compare@1"]:
        assert review["status"][item]["decision"]
    for item in ["claim:audit", "intent:deduplicate@1"]:
        assert not review["status"][item]["decision"]


def test_report_rejects_an_altered_review_basis(library, sample):
    s = edit(library, sample, "claim:audit", condition="Pilot.")
    ws = library._workspace(s["paper"]["id"])
    with ws._lock() as (_, state):
        state["research"]["versions"][s["head"]]["observations"][
            "source:unexpected"
        ] = {}
        store._commit(ws, state)
    with pytest.raises(store.Conflict):
        library.report(**args(s), version=s["head"])


def test_paper_dates_describe_the_starting_material_without_authority(library):
    basis = {
        "document": "Earlier working copy",
        "document_date": "2026-02-02",
        "decisions": "Researcher narrowed the scope.",
        "decision_date": "2026-02-04",
        "pending": "Check the denominator in the caption.",
    }
    state = library.create(
        title="Reference", question="What changed?", starting_point=basis
    )
    assert library.papers()[0]["starting_point"] == basis
    assert state["paper"]["starting_point"] == basis
    assert not state["record"].get("approvals")
    assert "starting_point" not in state["record"]["plan"]
    assert "Earlier working copy" not in str(
        library.handoff(**args(state), ref="question")
    )
    v = apply(
        library,
        state,
        {"op": "edit", "ref": "question", "values": {"audience": "Planners"}},
        alternative="Review",
    )
    assert (
        library.read(state["paper"]["id"], v["branch"])["paper"]["starting_point"]
        == basis
    )
    with pytest.raises(ValueError, match="Describe"):
        library.create(
            title="No label",
            question="Q",
            starting_point={"document_date": "2026-02-02"},
        )
    for invalid in (
        {"document": "Example", "document_date": "2025-02-29"},
        {"document": "Example", "document_date": "20260202"},
        {"approved": True},
    ):
        with pytest.raises(ValueError):
            library.create(title="Invalid", question="Q", starting_point=invalid)
    assert len(library.papers()) == 1


def test_textual_journal_reference_is_discoverable_but_carries_no_status(library):
    s = new(library)
    pid = s["paper"]["id"]
    rows = library.core.data["notes"]
    old = rows[0]
    cited = {**old, "id": "jrn_later", "content": f"Replaces the observation ({JID})."}
    misleading = {**old, "id": "jrn_else", "content": "Also see " + JID + "-different."}
    rows.extend([misleading, cited])
    before = manifest(library.root / pid)
    page = library.mentions(pid, JID)
    assert [x["id"] for x in page["rows"]] == ["jrn_later"]
    assert page["rows"][0]["excerpt"] == cited["content"]
    assert "superseded_by" not in page["rows"][0]
    assert library.inspect(pid, "journal", JID)["rows"][0]["status"] == "active"
    assert manifest(library.root / pid) == before
    with pytest.raises(ValueError):
        library.mentions(pid, CID)
    with pytest.raises(ValueError):
        library.mentions(pid, JID, offset=-1)
    rows.insert(1, {**old, "id": "jrn_wrong", "project_id": "prj_wrong"})
    with pytest.raises(core.Unavailable):
        library.mentions(pid, JID)


def test_text_references_continue_without_repeating_matches(library):
    pid = new(library)["paper"]["id"]
    rows = library.core.data["notes"]
    rows.extend(
        {**rows[0], "id": "jrn_item" + str(i), "content": "See " + JID + "."}
        for i in range(29)
    )
    first = library.mentions(pid, JID)
    second = library.mentions(pid, JID, first["next"])
    assert second["next"] is None
    assert len(first["rows"]) + len(second["rows"]) == 29
    assert len({r["id"] for r in first["rows"] + second["rows"]}) == 29


def test_preview_identifies_only_confirmed_items_in_scope_and_invalidates_old_preview(
    library, sample
):
    library.snapshot(**current(sample))
    cmd = {"op": "edit", "ref": "claim:audit", "values": {"condition": "One week."}}
    before = library.change(**args(sample), cmd=cmd)
    confirm(library, sample, ["intent:compare@1"])
    independent = library.change(**args(sample), cmd=cmd)
    assert before["preview"] == independent["preview"]
    confirm(library, sample, ["intent:deduplicate@1"])
    with pytest.raises(store.Conflict):
        library.change(**args(sample), cmd=cmd, preview=before["preview"])
    next_view = library.change(**args(sample), cmd=cmd, alternative="One week")
    assert set(next_view["confirmed"]) == {"intent:deduplicate@1"}
    copy = library.change(
        **args(sample), cmd=cmd, alternative="One week", preview=next_view["preview"]
    )
    assert (
        library.report(**args(copy), version=copy["head"])["confirmed"]
        == next_view["confirmed"]
    )
    assert library.review(**current(sample))["status"]["intent:deduplicate@1"][
        "decision"
    ]


def test_feedback_responses_retain_attribution_and_never_approve_or_overwrite(
    library, sample
):
    current_state = library.discuss(
        **args(sample),
        ref="intent:compare@1",
        channel="collaborator",
        message="What changes when we count visitors?",
        author="Coauthor",
    )
    note = current_state["discussion"][0]
    dest = "claim:rank"
    body = dict(
        **args(current_state),
        note=note["id"],
        author="Author",
        reason="The two rankings are already explained.",
    )
    packet = library.root / sample["paper"]["id"] / "packet"
    bytes_before = manifest(packet)
    kept = library.respond(**body, ref=note["ref"], action="keep")
    first = kept["discussion"][-1]
    assert kept["head"] == sample["head"] and kept["record"] == sample["record"]
    assert kept["discussion"][0] == note
    assert not library.review(**current(kept))["decisions"]
    with pytest.raises(store.Conflict):
        library.respond(**body, ref=note["ref"], action="explain")
    with pytest.raises(ValueError, match="keep this item"):
        library.change(
            **args(kept),
            cmd={"op": "edit", "ref": note["ref"], "values": {"text": "Explain more."}},
            note=first["id"],
        )
    with pytest.raises(ValueError, match="latest response"):
        library.change(
            **args(kept),
            cmd={"op": "edit", "ref": note["ref"], "values": {"text": "Explain more."}},
            note=note["id"],
        )
    with pytest.raises(ValueError):
        library.respond(
            **body, action="discuss", ref="exhibit:routes", previous=first["id"]
        )
    body.update(reason="Is the pilot week part of the scientific claim?")
    focused = library.respond(**body, action="discuss", ref=dest, previous=first["id"])
    latest = focused["discussion"][-1]
    assert latest["responds_to"] == note["id"]
    proposal = {"op": "edit", "ref": dest, "values": {"condition": "During the pilot."}}
    view = library.change(**args(focused), cmd=proposal, note=latest["id"])
    assert set(view["change"]["impacted_intents"]) == {"define", "compare", "explain"}
    redirect = library.respond(
        **body, action="explain", ref="paragraph:comparison", previous=latest["id"]
    )
    with pytest.raises(store.Conflict):
        library.change(
            **args(focused), cmd=proposal, note=latest["id"], preview=view["preview"]
        )
    revised = redirect["discussion"][-1]
    alt = apply(
        library,
        redirect,
        {
            "op": "edit",
            "ref": revised["ref"],
            "values": {"entry": "The reader knows the unit."},
        },
        note=revised["id"],
        alternative="Test explanation",
    )
    assert [m["id"] for m in alt["discussion"]] == [note["id"], revised["id"]]
    proof = library.report(**args(alt), version=alt["head"])
    assert proof["original"] == note and proof["note"] == revised
    assert manifest(packet) == bytes_before
    assert not library.review(**current(redirect))["decisions"]
    assert len(library.read(sample["paper"]["id"])["discussion"]) == 4


def test_historical_feedback_can_be_redirected_without_replaying_a_stale_proposal(
    library, sample
):
    n = library.discuss(
        **args(sample),
        ref="intent:compare@1",
        channel="collaborator",
        message="Who should read this example?",
        author="Coauthor",
    )
    v = edit(library, n, "intent:compare@1", text="Ask the reader to compare routes.")
    response = library.respond(
        **args(v),
        note=n["discussion"][0]["id"],
        action="explain",
        ref="intent:compare@2",
        author="Author",
        reason="Introduce the audience here.",
    )
    assert response["head"] == v["head"]
    assert response["discussion"][-1]["ref"] == "intent:compare@2"
    with pytest.raises(ValueError):
        library.respond(
            **args(v),
            note=n["discussion"][0]["id"],
            action="keep",
            ref="intent:compare@1",
            author="Author",
            reason="Retain.",
            previous=response["discussion"][-1]["id"],
        )


def test_report_for_a_claim_and_its_origin_preserves_preview_order_on_disk(library):
    s = new(library)
    cmd = capture_command(library, s)
    preview = library.change(**args(s), cmd=cmd)
    v = library.change(**args(s), cmd=cmd, preview=preview["preview"])
    reopened = store.Library(library.root, library.core)
    saved = reopened.report(**args(v), version=v["head"])
    assert saved["impact"] == preview["impact"]
    assert len(saved["impact"]["direct"]) == 2
