"""Read reviewed Core response bytes in a local packet. No network client."""

from __future__ import annotations

from .io_utils import dump, identifier, inside, read_json, require, sha


def binding(item):
    """Key an observation of currency to one selection, independent of its local wording."""
    return sha(
        dump(
            [
                item.get("origin"),
                item.get("source_id"),
                item.get("captured_sha256"),
                item.get("snapshot", {}).get("verification_sha256"),
            ]
        )
    )


def _journal(data):
    fields = ("status", "confidence", "updated_at", "source", "superseded_by")
    require(
        data.get("confidence")
        in {"hypothesis", "tested", "verified", "retracted", "superseded"}
        and "status" in data
        and isinstance(data.get("content"), str)
        and data["content"].strip(),
        "incomplete journal snapshot",
    )
    reasons = []
    if (
        data["status"] != "active"
        or data["confidence"] in ("retracted", "superseded")
        or data.get("superseded_by")
    ):
        reasons.append("Use an active journal entry or check its replacement.")
    return {k: data.get(k) for k in fields}, reasons


def _claim(data, spec, journal):
    require(
        data.get("source_entry_id") == journal["source_id"],
        "claim belongs to a different journal entry",
    )
    revision = spec.get("scope_revision")
    require(
        type(revision) is int and revision >= 0,
        "identify the observed claim scope revision",
    )
    contract = data.get("scope_contract") or {}
    require(isinstance(contract, dict), "invalid scope contract")
    reasons = []
    if "journal_sha256" in spec and spec["journal_sha256"] != journal.get(
        "captured_sha256"
    ):
        reasons.append(
            "The originating journal changed. Inspect and select this claim again."
        )
    if not (
        revision
        and data.get("scope_readiness") == "ready"
        and type(data.get("scope_revision")) is int
        and data.get("scope_revision") == revision
        and type(contract.get("revision")) is int
        and contract.get("revision") == revision
        and contract.get("review_status") == "reviewed"
        and contract.get("claim_id") == data["id"]
        and contract.get("project_id") == data["project_id"]
        and contract.get("conditions")
        and contract.get("prohibited_extensions")
    ):
        reasons.append(
            "Check the current reviewed claim scope, revision, conditions and exclusions."
        )
    if (
        data.get("stale") is not False
        or data.get("currentness", {}).get("is_current") is not True
        or data.get("contradicted") is not False
        or data.get("evidence_status")
        not in {"supported", "partially_supported", "inconclusive", "unassessed"}
        or any(f.get("severity") == "block" for f in data.get("scope_findings", []))
    ):
        reasons.append("Review stale, disputed or incomplete claim evidence.")
    if (
        data.get("evidence_status")
        in {"unassessed", "inconclusive", "partially_supported"}
        and not spec.get("use_limit", "").strip()
    ):
        reasons.append(
            "Specify what this limited evidence permits (e.g., report an open hypothesis)."
        )
    require(
        isinstance(data.get("content"), str) and data["content"].strip(),
        "missing claim text",
    )
    fields = (
        "content",
        "source_entry_id",
        "verified",
        "evidence_status",
        "scope_revision",
        "scope_readiness",
        "currentness",
        "contradicted",
        "stale",
        "updated_at",
        "scope_findings",
    )
    result = {k: data.get(k) for k in fields}
    result["scope_contract"] = {
        k: contract.get(k)
        for k in (
            "id",
            "conditions",
            "extension_policy",
            "allowed_extensions",
            "prohibited_extensions",
            "uncertainty",
            "uncertainty_note",
            "falsifier_status",
            "falsifier",
        )
    }
    return result, reasons


def links(record, item):
    """Every Core claim explicitly depends on a journal use in the same paper."""
    spec = item.get("snapshot")
    if spec is None:
        return []
    require(
        isinstance(spec, dict)
        and spec.get("kind")
        in ("journal", "claim", "decision", "observation", "literature"),
        "unknown Core snapshot kind",
    )
    identifier(record["plan"].get("source_project_id"))
    identifier(item["source_id"])
    if spec["kind"] != "claim":
        return []
    key = identifier(spec.get("journal"))
    journal = record.get("evidence", {}).get(key, {})
    require(
        journal.get("snapshot", {}).get("kind") == "journal",
        "bind this claim to its journal snapshot",
    )
    return ["source:" + key]


def _other(kind, data):
    if kind == "decision":
        require(isinstance(data.get("question"), str), "missing decision question")
        reasons = (
            []
            if data.get("status") == "active" and not data.get("superseded_by")
            else ["Inspect the current decision and any successor."]
        )
        keys = (
            "question",
            "chosen",
            "status",
            "decided_by",
            "scope_version",
            "superseded_by",
            "updated_at",
        )
    elif kind == "observation":
        require(data.get("name") and data.get("run_id"), "incomplete observation")
        require(
            all(
                r.get("project_id") == data["project_id"]
                and r.get("observation_id") == data["id"]
                for field in ("locators", "claim_relations")
                for r in data.get(field, [])
            ),
            "observation links belong to another record",
        )
        reasons = (
            []
            if data.get("locators")
            else ["Check the observation against an exact evidence locator."]
        )
        keys = (
            "name",
            "run_id",
            "summary",
            "direction",
            "value_real",
            "value_text",
            "unit",
            "uncertainty_note",
            "observed_at",
            "audit",
            "locators",
            "claim_relations",
        )
    else:
        require(data.get("title"), "missing literature title")
        reasons = (
            ["Review the excluded literature entry."]
            if data.get("status") == "excluded"
            else []
        )
        keys = ("title", "doi", "year", "venue", "status", "updated_at")
    return {k: data.get(k) for k in keys}, reasons


def observe(record, item, data):
    spec = item["snapshot"]
    require(
        data.get("project_id") == record["plan"]["source_project_id"]
        and data.get("id") == item["source_id"],
        "Core snapshot identity or contents changed",
    )
    if spec["kind"] == "journal":
        summary, reasons = _journal(data)
        if data.get("source") != "pi":
            uses = {
                key
                for claim in record.get("claims", {}).values()
                for key in claim.get("directions", {})
            }
            require(
                not any(
                    record["evidence"][key].get("source_id") == item["source_id"]
                    for key in uses
                ),
                "Choose researcher input for a decision link. Keep other journals as sources.",
            )
    elif spec["kind"] == "claim":
        summary, reasons = _claim(data, spec, record["evidence"][spec["journal"]])
        if item.get("origin") and not spec.get("verification_sha256"):
            reasons.append(
                "The Core verification report is unavailable. Inspect and select the claim again."
            )
    else:
        summary, reasons = _other(spec["kind"], data)
    if spec.get("locator_id"):
        require(
            any(
                loc.get("id") == spec["locator_id"] for loc in data.get("locators", [])
            ),
            "Selected evidence locator is missing.",
        )
    return {"project_id": data["project_id"], **summary}, reasons


def describe(record, nodes, packet):
    """Project only selected fields. Manuscript authors still review the source text."""
    for key, item in record.get("evidence", {}).items():
        spec = item.get("snapshot")
        if spec is None:
            continue
        node = nodes["source:" + key]
        body = node["content"]
        if not body.get("file_sha256"):
            continue
        path = inside(packet, item.get("path", "basis.md"))
        require(
            path.stat().st_size <= 2 * 1024 * 1024,
            "Core response exceeds this offline view's limit",
        )
        data = read_json(path)
        require(
            sha(path.read_bytes()) == body["file_sha256"]
            and data.get("project_id") == record["plan"]["source_project_id"]
            and data.get("id") == item["source_id"],
            "Core snapshot identity or contents changed",
        )
        if item.get("captured_sha256"):
            require(
                body["file_sha256"] == item["captured_sha256"],
                "Core snapshot contents changed",
            )
        body["observed"], reasons = observe(record, item, data)
        node["gaps"].extend(reasons)
