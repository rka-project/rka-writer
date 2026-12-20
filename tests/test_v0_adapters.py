"""V0 admission checks, plus offline replay against optional local checkouts."""

import os
import shutil
from pathlib import Path

import pytest

from rka_writer import adapters
from rka_writer.io_utils import dump, manifest, read_json, sha

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "docs/contracts/revision-handoff-v1/example"


@pytest.fixture
def sample(tmp_path):
    shutil.copytree(EXAMPLE / "packet", tmp_path / "packet")
    shutil.copyfile(EXAMPLE / "manifest.json", tmp_path / "manifest.json")
    admission = read_json(EXAMPLE / "revision-events.json")[1]
    return tmp_path, admission, read_json(EXAMPLE / "revision.json")


def preview_event(payload):
    event = read_json(EXAMPLE / "revision-events.json")[2]
    event["payload"] = payload
    return event


def checkout(variable, *defaults):
    if variable in os.environ:
        return Path(os.environ[variable])
    for path in defaults:
        if path.is_dir():
            return path
    pytest.skip(f"Set {variable} to run the optional local adapter integration")


@pytest.fixture
def suite():
    return checkout("RKA_SUITE_ROOT", REPO.parent / "fu-research-suite")


@pytest.mark.parametrize(
    "change", ["extra-file", "different-evidence", "changed-record", "symlink"]
)
def test_changed_packet_stops_before_invoking_suite(sample, monkeypatch, change):
    root, admission, plan = sample
    packet = root / "packet"
    if change == "extra-file":
        (packet / "extra.md").write_text("unexpected input")
    elif change == "different-evidence":
        (packet / "basis.md").write_text("The author withdrew this decision.")
    elif change == "changed-record":
        admission["payload"]["record"]["sha256"] = "0" * 64
    else:
        (packet / "linked.md").symlink_to(root / "manifest.json")
    monkeypatch.setattr(
        adapters, "_invoke", lambda *a, **kw: pytest.fail("untrusted packet")
    )
    with pytest.raises(ValueError):
        adapters.build_preview(root, admission, plan, root)
    assert not (root / "preview").exists()


@pytest.mark.parametrize(
    "change",
    [
        "new-target",
        "old-span",
        "out-of-bounds",
        "context",
        "wrong-use",
        "unlinked-edit",
        "missing-binding",
        "invented-locator",
        "substituted-file",
        "extra-source",
        "unknown-field",
    ],
)
def test_unadmitted_scope_fails_before_preview(sample, monkeypatch, change):
    root, admission, plan = sample
    binding = admission["payload"]["bindings"][0]
    target = plan["targets"][0]
    edit = target["edits"][0]
    source = plan["sources"]["basis-1"]
    if change == "new-target":
        target["path"] = "../main.tex"
    elif change == "old-span":
        edit["old"] = "in one lab"
    elif change == "out-of-bounds":
        binding["editable_end"] += 1
    elif change == "context":
        binding["editable_start"] = len("In order to ")
    elif change == "wrong-use":
        binding["evidence_use_ids"] = []
    elif change == "unlinked-edit":
        target["edits"].append(dict(edit, old="The neighboring sentence."))
    elif change == "missing-binding":
        admission["payload"]["bindings"].clear()
    elif change == "invented-locator":
        source["locator"] = "another instruction"
    elif change == "substituted-file":
        source.update(
            path="record.json", sha256=admission["payload"]["record"]["sha256"]
        )
    elif change == "extra-source":
        plan["sources"]["alias"] = source
    else:
        plan["apply"] = True
    monkeypatch.setattr(
        adapters, "_invoke", lambda *a, **kw: pytest.fail("unapproved edit")
    )
    with pytest.raises(ValueError):
        adapters.build_preview(root, admission, plan, root)


def test_byte_bounds_cannot_split_a_character(sample, monkeypatch):
    root, admission, plan = sample
    edit = plan["targets"][0]["edits"][0]
    edit.update(old="测试一下。", new="测试两次。")
    admission["payload"]["bindings"][0].update(
        original_sha256=sha(edit["old"].encode()),
        editable_start=1,
        editable_end=len(edit["old"].encode()),
    )
    monkeypatch.setattr(
        adapters, "_invoke", lambda *a, **kw: pytest.fail("invalid UTF-8 span")
    )
    with pytest.raises(UnicodeDecodeError):
        adapters.build_preview(root, admission, plan, root)


def test_reviewer_rejects_annotated_source_before_indexing(sample, monkeypatch):
    root, _, _ = sample
    monkeypatch.setattr(
        adapters, "_invoke", lambda *a, **kw: pytest.fail("private text escaped")
    )
    for body in ((root / "packet/main.tex").read_text(), "<!-- internal -->\nDraft."):
        with pytest.raises(ValueError, match="private annotations"):
            adapters.reader_index(body, root)


def test_native_reviewer_indexes_only_the_clean_edition():
    reviewer = checkout(
        "RKA_REVIEWER_ROOT",
        REPO.parent / "review-academic-writing",
        REPO.parent.parent / "academic-reviewer",
    )
    clean = (EXAMPLE / "reader.txt").read_text()
    index = adapters.reader_index(clean.replace("\n", "\r\n"), reviewer)
    assert index["text"] == clean
    assert (
        index["snapshot_id"] == read_json(EXAMPLE / "reader-report.json")["snapshot_id"]
    )


def test_exact_replay_preserves_human_files_and_detects_tampering(sample, suite):
    root, admission, plan = sample
    before = manifest(root / "packet")
    payload = adapters.build_preview(root, admission, plan, suite)
    event = preview_event(payload)
    assert (
        payload["edits"]
        == read_json(EXAMPLE / "revision-events.json")[2]["payload"]["edits"]
    )
    assert (root / "preview/changes.diff").read_bytes() == (
        EXAMPLE / "changes.diff"
    ).read_bytes()
    assert manifest(root / "preview/candidate") == manifest(EXAMPLE / "candidate")
    assert adapters.build_preview(root, admission, plan, suite) == payload
    assert adapters.verify_preview(root, admission, event, suite) == payload
    assert not read_json(root / payload["raw_checks"]["path"])["blocking"]

    plan["targets"][0]["edits"][0]["new"] = "A different proposed sentence."
    with pytest.raises(ValueError, match="differ"):
        adapters.build_preview(root, admission, plan, suite)
    assert adapters.verify_preview(root, admission, event, suite) == payload
    (root / "preview/candidate/main.tex").write_text("An intervening edit.")
    with pytest.raises(ValueError, match="differ"):
        adapters.verify_preview(root, admission, event, suite)
    assert (root / "preview/candidate/main.tex").read_text() == "An intervening edit."
    assert manifest(root / "packet") == before


def test_bound_loss_is_recorded_even_when_explicitly_planned(sample, suite):
    root, admission, plan = sample
    original, changed = "Latency was below 12 ms.", "Latency was 12 ms."
    target = plan["targets"][0]
    target["edits"][0].update(old=original, new=changed)
    (root / "packet/main.tex").write_bytes(original.encode())
    files = manifest(root / "packet")
    target["base_sha256"] = files["main.tex"]
    (root / "manifest.json").write_bytes(dump(files))
    admission["manifest_sha256"] = sha(dump(files))
    admission["payload"]["bindings"][0].update(
        original_sha256=files["main.tex"], editable_end=len(original)
    )
    payload = adapters.build_preview(root, admission, plan, suite)
    checks = read_json(root / payload["raw_checks"]["path"])
    assert checks["blocking"]
    assert checks["results"][0]["summary"]["revision_plan"] is None
    assert any(
        item["severity"] == "CRITICAL" and item["check"] == "H1-comparator"
        for item in checks["results"][0]["findings"]
    )
    event = preview_event(payload)
    with pytest.raises(ValueError, match="different revisions"):
        adapters.verify_preview(root, admission, event, suite)
    event["manifest_sha256"] = admission["manifest_sha256"]
    adapters.verify_preview(root, admission, event, suite)


def test_suite_does_not_follow_external_input_from_a_replacement(sample, suite):
    root, admission, plan = sample
    plan["targets"][0]["edits"][0]["new"] = r"\input{../private.tex}"
    with pytest.raises(ValueError, match="Multi-file"):
        adapters.build_preview(root, admission, plan, suite)
    assert not (root / "preview").exists()


def test_one_split_uses_one_native_edit_and_both_new_intent_versions(sample, suite):
    root, admission, plan = sample
    packet = root / "packet"
    record = read_json(packet / "record.json")
    payload = admission["payload"]
    base = payload["bindings"][0]
    intent = record["intents"][0]
    original = (packet / "main.tex").read_text().splitlines()
    old = "\n".join(original[2:4])
    new = (
        "% writer-intent: a@1 | State the planned comparison.\n"
        "We plan to compare both methods.\n"
        "% writer-intent: b@1 | Explain the measurement and setting.\n"
        "We plan to measure latency in one lab."
    )
    plan["targets"][0]["edits"][0].update(old=old, new=new)
    destinations = [{"intent_id": k, "version": 1} for k in ("a", "b")]
    remap = {
        "operation": "split-from",
        "meaning": "asserted_preserved",
        "retired": [base["intent"]],
        "retained_as": destinations,
    }
    payload["remaps"] = record["remaps"] = [remap]
    payload["bindings"] = [
        dict(
            base,
            intent=ref,
            original_sha256=sha(old.encode()),
            editable_end=len(old.encode()),
        )
        for ref in destinations
    ]
    record["intents"] = [dict(intent, status="retired")] + [
        dict(intent, **ref) for ref in destinations
    ]
    record["approvals"]["meaning-1"].update(targets=["a@1", "b@1"])
    (packet / "record.json").write_bytes(dump(record))
    payload["record"]["sha256"] = sha(dump(record))
    (root / "manifest.json").write_bytes(dump(manifest(packet)))
    admission["manifest_sha256"] = sha((root / "manifest.json").read_bytes())
    result = adapters.build_preview(root, admission, plan, suite)
    assert result["edits"] == [
        {"target": "main.tex", "edit_index": 0, "intents": destinations}
    ]
    assert new in (root / "preview/candidate/main.tex").read_text()
