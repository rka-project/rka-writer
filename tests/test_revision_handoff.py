"""Offline conformance checks for the RFC 0004 examples, not a Writer runtime."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

CONTRACT = Path(__file__).resolve().parents[1] / "docs/contracts/revision-handoff-v1"
EXAMPLE = CONTRACT / "example"
SCHEMA = json.loads((CONTRACT / "handoff.schema.json").read_bytes())
VALIDATOR = Draft202012Validator(SCHEMA)


def read(path):
    return json.loads((EXAMPLE / path).read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    return digest((EXAMPLE / path).read_bytes())


def check_files(obj):
    if isinstance(obj, list):
        for element in obj:
            check_files(element)
    elif isinstance(obj, dict):
        if set(obj) == {"path", "sha256"}:
            assert file_hash(obj["path"]) == obj["sha256"]
        for value in obj.values():
            check_files(value)


def test_example_lineage_and_artifacts():
    Draft202012Validator.check_schema(SCHEMA)
    seq = read("revision-events.json") + read("no-change-events.json")
    seen = {}
    for event in seq:
        VALIDATOR.validate(event)
        assert event["id"] not in seen
        assert set(event["parents"]) <= seen.keys()
        assert event["manifest_sha256"] == file_hash("manifest.json")
        for field in ("project_id", "paper_id", "round_id", "base_revision", "core_project_id"):
            assert event.get(field) == seq[0].get(field)
        check_files(event["payload"])
        seen[event["id"]] = event
    for folder, name in [("packet", "manifest.json"), ("candidate", "candidate-manifest.json")]:
        manifest = read(name)
        VALIDATOR.evolve(schema=SCHEMA["$defs"]["manifest"]).validate(manifest)
        root = EXAMPLE / folder
        assert manifest == {
            f.relative_to(root).as_posix(): digest(f.read_bytes())
            for f in root.rglob("*") if f.is_file()
        }
    assert seen["delivery-1"]["payload"]["state"] == "pending"
    assert seen["delivery-1"]["payload"]["content_sha256"] == file_hash("candidate-manifest.json")


def test_sample_native_plan_and_blind_packet():
    plan = read("revision.json")
    _, admission, preview, review, decision, _ = read("revision-events.json")
    assert plan["version"] == 1
    manifest = read("manifest.json")
    for source in plan["sources"].values():
        assert manifest[source["path"]] == source["sha256"]
    target, = plan["targets"]
    link, = preview["payload"]["edits"]
    binding, = admission["payload"]["bindings"]
    assert target["path"] == link["target"] == binding["target"]
    assert manifest[target["path"]] == target["base_sha256"]
    assert link["intents"] == [binding["intent"]]
    edit = target["edits"][link["edit_index"]]
    assert set(edit["source_ids"]) <= plan["sources"].keys()
    old, new = edit["old"].encode(), edit["new"].encode()
    assert binding["original_sha256"] == digest(old)
    start, end = binding["editable_start"], binding["editable_end"]
    assert 0 <= start < end <= len(old)
    assert new.startswith(old[:start]) and new.endswith(old[end:])
    base = (EXAMPLE / "packet" / target["path"]).read_bytes()
    candidate = (EXAMPLE / "candidate" / target["path"]).read_bytes()
    assert base.count(old) == 1 and base.replace(old, new) == candidate
    assert b"writer-intent:" in candidate
    visible = (EXAMPLE / "reader.txt").read_bytes()
    assert visible.strip() == new and b"writer-intent:" not in visible
    assert digest(visible) == review["payload"]["snapshot_sha256"]
    assert review["payload"]["snapshot_id"] == read("reader-report.json")["snapshot_id"]
    for finding in review["payload"]["findings"]:
        assert visible.count(finding["quote"].encode()) == 1
    for item in (review, decision):
        assert item["payload"]["candidate_sha256"] == file_hash("candidate-manifest.json")


def check_decisions(events):
    """Resolve the two example histories against their independent author records."""
    seen, heads, ancestry = {}, {}, {}
    for event in events:
        data = event["payload"]
        parents = event["parents"]
        history = set(parents).union(*(ancestry[p] for p in parents))
        if event["kind"] == "request":
            key = data["request_id"]
            assert data.get("previous") == heads.get(key)
            if data["event"] == "resolved":
                ref = data["resolution_ref"]
                assert heads[key] in ancestry[ref]
                assert key in seen[ref]["payload"]["request_ids"]
                assert seen[ref]["payload"]["outcome"] in ("accept", "reject", "no_change")
            heads[key] = event["id"]
        if event["kind"] == "disposition":
            records = read(data["decision_record"]["path"])["decisions"]
            record, = [r for r in records if r["id"] == data["decision_id"]]
            for field in ("paper_id", "project_id", "round_id", "base_revision", "manifest_sha256"):
                assert event[field] == record[field]
            for field in ("request_ids", "outcome", "candidate_sha256", "finding_actions"):
                assert data.get(field) == record.get(field)
            assert set(record["request_events"]) == {heads[k] for k in data["request_ids"]}
            assert set(record["request_events"]) <= history
            if data["outcome"] == "accept":
                assert record["preview_id"] in parents
                assert seen[record["preview_id"]]["kind"] == "preview"
        seen[event["id"]] = event
        ancestry[event["id"]] = history


def test_old_resolution_cannot_close_a_reopened_request():
    check_decisions(read("revision-events.json"))
    history = read("no-change-events.json")
    check_decisions(history)
    reopened, stale = deepcopy(history[-1]), deepcopy(history[-1])
    reopened["id"], stale["id"] = "req-4", "req-5"
    reopened["payload"].update(event="reopened", previous="req-3", reason="New evidence")
    del reopened["payload"]["resolution_ref"]
    stale["payload"]["previous"] = "req-4"
    VALIDATOR.validate(reopened)
    VALIDATOR.validate(stale)
    with pytest.raises(AssertionError):
        check_decisions(history + [reopened, stale])


def test_author_decision_is_bound_to_one_base():
    history = read("revision-events.json")
    for event in history:
        event["base_revision"] = "local:08"
    with pytest.raises(AssertionError):
        check_decisions(history)


def test_delivery_receipts_do_not_transfer_between_targets():
    first = read("revision-events.json")[-1]
    other = deepcopy(first)
    other["id"] = "delivery-2"
    other["payload"].update(delivery_id="send-2", target_id="second-draft")
    result = deepcopy(first)
    result["id"] = "receipt-1"
    result["payload"].update(
        previous=first["id"], authorization_ref="allow-1", state="verified",
        receipt={"path": "example-receipt.json", "sha256": "a" * 64},
        observed_revision="synthetic:08",
    )
    for event in (first, other, result):
        VALIDATOR.validate(event)
    incomplete = deepcopy(result)
    del incomplete["payload"]["receipt"]
    assert not VALIDATOR.is_valid(incomplete)

    # The envelope checks shape. The receiver must also reconcile the action.
    def applies_to(start):
        keys = ("action", "target_id", "delivery_id", "content_sha256")
        return (
            start["id"] == result["payload"]["previous"]
            and start["parents"] == result["parents"]
            and all(start["payload"][k] == result["payload"][k] for k in keys)
        )

    assert applies_to(first)
    assert not applies_to(other)
    result["payload"]["target_id"] = other["payload"]["target_id"]
    assert not applies_to(first)
    assert not applies_to(other)


def test_partial_or_wrongly_attributed_messages_are_rejected():
    request, admission, preview, review, decision, delivery = read("revision-events.json")
    request["producer"] = "rka-writer"
    admission["payload"]["core_bindings"] = [
        {"entity_id": "clm_demo", "locator": "table 1", "snapshot_sha256": "a" * 64}
    ]
    preview["payload"]["diff"]["path"] = "export/../private"
    review["payload"]["verdict"] = "approved"
    del decision["payload"]["candidate_sha256"]
    delivery["payload"]["state"] = "verified"
    for event in (request, admission, preview, review, decision, delivery):
        assert not VALIDATOR.is_valid(event), event["kind"]
    admission["core_project_id"] = "prj_example"
    assert not VALIDATOR.is_valid(admission)
    admission["payload"]["core_bindings"][0]["scope_revision"] = 1
    VALIDATOR.validate(admission)


def test_meaning_changing_split_needs_lineage_and_a_decision():
    event = read("revision-events.json")[1]
    remap = {
        "operation": "split-from", "meaning": "changed",
        "retired": [{"intent_id": "old", "version": 2}],
        "retained_as": [{"intent_id": "left", "version": 1}],
    }
    event["payload"]["remaps"] = [remap]
    assert not VALIDATOR.is_valid(event)
    remap["retained_as"].append({"intent_id": "right", "version": 1})
    assert not VALIDATOR.is_valid(event)
    remap["decision_id"] = "changed-scope"
    VALIDATOR.validate(event)
