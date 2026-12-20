"""Bounded local CLI adapters. Writer never applies a plan or starts a model."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .io_utils import dump, inside, manifest, read_json, require, sha
from .workspace import source_name, validate_event

_SUITE = "fu-research-suite/skills/grounded-review-and-polish/scripts"
_REVIEWER = "skills/review-academic-writing/scripts/review_packets.py"
_ARTIFACTS = {
    "plan": "revision.json",
    "candidate_manifest": "candidate-manifest.json",
    "diff": "changes.diff",
    "raw_checks": "raw-checks.json",
}


def _invoke(repo, script, directory, *args, lint=False):
    """Use fixed tools in explicitly trusted checkouts, never packet-supplied code."""
    executable = inside(Path(repo).absolute(), script)
    require(executable.is_file(), f"Missing offline tool: {executable.name}")
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", executable, *args],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"Unable to run {executable.name}") from error
    if result.returncode and not (lint and result.returncode == 1):
        reason = result.stderr.decode("utf-8", errors="replace").strip()[:320]
        raise ValueError(f"{executable.name} failed: {reason}")
    return result


def reader_index(text: str, reviewer: Path) -> dict:
    """Index an already cleaned visible edition using Reviewer's native offline command."""
    require(isinstance(text, str) and text.strip(), "Reader edition is empty")
    require(
        not re.search(
            r"writer-intent:|<!--|^\s*%|\\(?:documentclass|begin\{document\})",
            text,
            re.IGNORECASE | re.MULTILINE,
        ),
        "Reader edition contains private annotations",
    )
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "reader.txt").write_bytes(text.encode())
        _invoke(
            reviewer,
            _REVIEWER,
            path,
            "index",
            "--input",
            "reader.txt",
            "--out",
            "index.json",
        )
        index = read_json(path / "index.json")
    normalized = text.replace("\r\n", "\n")
    require(
        index.get("text") == normalized
        and index.get("snapshot_id") == "sha256:" + sha(normalized.encode()),
        "Reviewer returned an index for a different edition",
    )
    return index


def _packet(root, admission):
    validate_event(admission)
    require(admission["kind"] == "admission", "Expected a Writer admission")
    require(
        not admission.get("core_project_id")
        and not admission["payload"]["core_bindings"],
        "Offline preview cannot revalidate live Core evidence",
    )
    saved = inside(root, "manifest.json")
    files = read_json(saved)
    require(
        sha(saved.read_bytes()) == admission["manifest_sha256"]
        and files == manifest(root / "packet"),
        "Stale or incomplete frozen packet",
    )
    require(
        admission["payload"]["record"]
        == {"path": "packet/record.json", "sha256": files.get("record.json")},
        "Admission references a different manuscript record",
    )
    return files


def _keys(obj, names):
    require(
        isinstance(obj, dict) and set(obj) == set(names.split()),
        f"Expected fields: {names}",
    )


def _bindings(payload, record, target):
    """Group one intent per span, except for explicit one-to-many remaps."""
    require(
        record.get("remaps", []) == payload["remaps"],
        "Remaps differ from the admitted record",
    )
    intents = {(i["intent_id"], i["version"]): i for i in record["intents"]}
    require(len(intents) == len(record["intents"]), "Ambiguous record intent")
    groups, used = {}, set()
    for binding in payload["bindings"]:
        ref = binding["intent"]
        key = (ref["intent_id"], ref["version"])
        require(key in intents and key not in used, "Unknown or repeated intent")
        used.add(key)
        intent = intents[key]
        require(
            binding["target"] == target
            and intent.get("status") == "approved"
            and binding["decision_id"] == intent.get("decision_id")
            and binding["paragraph_id"]
            == intent.get("paragraph_id", record.get("paragraph_id"))
            and all(
                binding[k] == intent.get(k, [])
                for k in ("evidence_use_ids", "term_lock_ids")
            ),
            "Binding differs from the approved record",
        )
        groups.setdefault(binding["original_sha256"], []).append(binding)
    linked = []
    for remap in payload["remaps"]:
        require(remap["meaning"] != "undetermined", "Unresolved intent remap")
        destinations = remap["retained_as"]
        require(
            any(
                [b["intent"] for b in group] == destinations
                for group in groups.values()
            )
            and not any(i in linked for i in destinations),
            "Remap must bind one original span and unique destinations",
        )
        linked.extend(destinations)
    return groups, linked


def _match_edit(edit, group, linked, record, target, files, sources):
    old, new = edit["old"].encode(), edit["new"].encode()
    refs = [b["intent"] for b in group]
    require(
        len(group) == 1 or all(ref in linked for ref in refs),
        "Multiple intents without split",
    )
    start, end = group[0]["editable_start"], group[0]["editable_end"]
    require(0 <= start < end <= len(old), "Invalid editable span")
    # Decoding the two sides also rejects offsets inside a UTF-8 code point.
    prefix, suffix = old[:start], old[end:]
    prefix.decode()
    suffix.decode()
    require(
        new.startswith(prefix)
        and new.endswith(suffix)
        and new[start : len(new) - len(suffix)].strip(),
        "Edit changed protected context or emptied the sentence",
    )
    expected = set()
    for binding in group:
        require(
            (binding["editable_start"], binding["editable_end"]) == (start, end),
            "Remapped intents must share one editable interval",
        )
        require(
            binding["evidence_use_ids"], "Each admitted intent needs an evidence use"
        )
        for key in binding["evidence_use_ids"]:
            use = record["evidence"][key]
            source_id = use["source_id"]
            path = use.get("path", "basis.md")
            require(
                path in files
                and path not in (target, "record.json")
                and use["locator"].strip()
                and use["scope"].strip()
                and sources.get(source_id)
                == {
                    "path": path,
                    "sha256": files[path],
                    "locator": use["locator"],
                },
                "Source, locator or digest differs from the approved evidence use",
            )
            expected.add(source_id)
    ids = edit["source_ids"]
    require(
        expected
        and isinstance(ids, list)
        and len(ids) == len(expected)
        and set(ids) == expected,
        "Each edit requires the exact approved sources",
    )
    return refs


def _plan_links(root, payload, plan, files):
    _keys(plan, "version sources targets")
    require(
        type(plan["version"]) is int and plan["version"] == 1,
        "Expected native revision plan v1",
    )
    require(
        isinstance(plan["targets"], list) and len(plan["targets"]) == 1,
        "V0 supports a single manuscript target",
    )
    entry = plan["targets"][0]
    _keys(entry, "path base_sha256 edits")
    packet = root / "packet"
    record = read_json(packet / "record.json")
    target = source_name(packet)
    require(
        entry["path"] == target and entry["base_sha256"] == files[target],
        "Unexpected target or base",
    )
    require(isinstance(entry["edits"], list) and entry["edits"], "Missing edits")
    sources = plan["sources"]
    require(isinstance(sources, dict) and sources, "Missing sources")
    groups, linked = _bindings(payload, record, target)
    links, used = [], set()
    for index, edit in enumerate(entry["edits"]):
        _keys(edit, "old new source_ids")
        group = groups.pop(sha(edit["old"].encode()), None)
        require(group, "Edit does not match a unique admitted span")
        refs = _match_edit(edit, group, linked, record, target, files, sources)
        links.append({"target": target, "edit_index": index, "intents": refs})
        used.update(edit["source_ids"])
    require(not groups and used == set(sources), "Unused admissions or extra sources")
    return links


def _raw_checks(stage, suite, target):
    # Native diff follows TeX includes even without --follow-inputs. Never allow
    # this single-file path to inspect anything beyond the two scoped files.
    before, after = "packet/" + target, "candidate/" + target
    if target.endswith(".tex"):
        for name in (before, after):
            require(
                not re.search(
                    rb"\\(?:input|include|subfile|import)\b",
                    (stage / name).read_bytes(),
                ),
                "Multi-file TeX input is unsupported in a single-file preview",
            )
    result = _invoke(
        suite,
        f"{_SUITE}/verify_prose_fidelity.py",
        stage,
        "diff",
        "--before",
        before,
        "--after",
        after,
        "--json",
        lint=True,
    )
    raw = json.loads(result.stdout)
    findings = raw["findings"]
    require(
        raw["summary"]["total"] == len(findings)
        and raw["summary"]["revision_plan"] is None
        and raw["summary"]["before"] == before
        and raw["summary"]["after"] == after
        and all(
            f["severity"] in ("MAJOR", "CRITICAL", "MINOR", "INFO") for f in findings
        ),
        "Invalid or suppressed Suite result",
    )
    # Native diagnostics with tied positions can depend on set iteration order.
    findings.sort(key=dump)
    blocking = result.returncode == 1 or any(
        f["severity"] in ("MAJOR", "CRITICAL") for f in findings
    )
    return {
        "tool": "verify_prose_fidelity.py diff",
        "run_status": "completed",
        "blocking": blocking,
        "coverage": "Raw text lint only. Check intent comments and meaning separately.",
        "results": [raw],
    }


def _render(root, stage, admission, plan, suite):
    files = _packet(root, admission)
    links = _plan_links(root, admission["payload"], plan, files)
    target = links[0]["target"]
    stage.mkdir(mode=0o700)
    (stage / "revision.json").write_bytes(dump(plan))
    diff = _invoke(
        suite,
        f"{_SUITE}/preview_revision.py",
        stage,
        "revision.json",
        "--root",
        root / "packet",
        "--candidate-dir",
        "candidate",
    )
    candidates = manifest(stage / "candidate")
    require(
        set(candidates) == {target} and candidates[target] != files[target],
        "Unexpected candidate set",
    )
    (stage / "candidate-manifest.json").write_bytes(dump(candidates))
    (stage / "changes.diff").write_bytes(diff.stdout)
    # Stable relative paths keep lint output independent of the workspace.
    original = stage / "packet" / target
    original.parent.mkdir(parents=True, mode=0o700)
    original.write_bytes((root / "packet" / target).read_bytes())
    require(sha(original.read_bytes()) == files[target], "Source moved during preview")
    (stage / "raw-checks.json").write_bytes(dump(_raw_checks(stage, suite, target)))
    original.unlink()
    for parent in original.parents:
        if parent == stage:
            break
        parent.rmdir()
    _packet(root, admission)
    refs = {
        key: {"path": "preview/" + name, "sha256": sha((stage / name).read_bytes())}
        for key, name in _ARTIFACTS.items()
    }
    return {**refs, "edits": links}


def _preview(root, admission, plan, suite, expected=None):
    destination = inside(root, "preview")
    try:
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage = Path(tmp) / "output"
            payload = _render(root, stage, admission, plan, suite)
            if expected is not None:
                require(
                    payload == expected,
                    "Replayed preview differs from the recorded event",
                )
            if destination.exists() or expected is not None:
                require(
                    manifest(stage) == manifest(destination),
                    "Preview artifacts differ from replay. Freeze a new round",
                )
            else:
                stage.rename(destination)
            return payload
    except (OSError, TypeError, KeyError, AttributeError, IndexError) as exc:
        raise ValueError(f"Unable to prepare preview: {exc}") from exc


def build_preview(
    root: Path, admission: dict, plan: dict, suite: Path, reviewer: Path | None = None
) -> dict:
    """Build exactly one candidate under the workspace lock. Identical replay is safe."""
    return _preview(Path(root).absolute(), admission, plan, suite)


def verify_preview(
    root: Path,
    admission: dict,
    preview: dict,
    suite: Path,
    reviewer: Path | None = None,
) -> dict:
    """Independently replay frozen inputs without modifying any supplied artifacts."""
    root = Path(root).absolute()
    validate_event(admission)
    validate_event(preview)
    require(
        preview["kind"] == "preview"
        and preview["parents"] == [admission["id"]]
        and all(
            admission.get(key) == preview.get(key)
            for key in (
                "project_id",
                "paper_id",
                "core_project_id",
                "round_id",
                "base_revision",
                "manifest_sha256",
            )
        ),
        "Preview and admission belong to different revisions",
    )
    plan = read_json(inside(root, "preview/revision.json"))
    return _preview(root, admission, plan, suite, expected=preview["payload"])
