"""Review exact source bytes and attach them only to a private Writer plan."""

from __future__ import annotations

from copy import deepcopy

from ..core_snapshot import binding
from ..graph import _dependents, _intent_names
from ..io_utils import dump, identifier, inside, read_json, require, sha
from .core import Unavailable, details, now, parse, signal, title
from .edits import ROLES, edit, strict, text


def source_key(kind, key):
    return kind + "-" + sha(key.encode())[:16]


def local(before, cmd):
    """Preserve the exact supplied observation, with no claim of Core authority."""
    strict(cmd, ("op", "label", "locator", "scope", "content"))
    record = deepcopy(before)
    text(cmd["content"], required=True, limit=16000)
    raw = cmd["content"].encode()
    label = text(cmd["label"], required=True, limit=200)
    locator = text(cmd["locator"], required=True)
    digest = sha(raw)
    key = source_key("local", sha(dump([digest, locator])))
    require(
        key not in record["evidence"], "Already selected. Edit the local scope instead."
    )
    path = "local/" + digest + ".txt"
    record["evidence"][key] = {
        "source_id": key,
        "path": path,
        "label": label,
        "locator": locator,
        "scope": text(cmd["scope"]),
        "role": "context",
        "local_note": True,
        "captured_sha256": digest,
        "revision": digest,
    }
    return record, "source:" + key, {path: raw}


def inspect(core, pid, kind, key, linked_claim=None):
    sources, verification = core.bundle(pid, kind, key)
    if linked_claim is not None:
        require(
            kind == "observation"
            and any(
                r.get("claim_id") == linked_claim and r.get("status") == "active"
                for r in sources[-1].row.get("claim_relations", [])
            ),
            "This observation no longer has an active link to that claim. Refresh the list.",
        )
    return {
        "rows": [s.view() for s in sources],
        "verification": verification,
        "basis": {s.row["id"]: sha(s.raw) for s in sources},
        "verification_sha256": (verification or {}).get("sha256"),
    }


def guide(core, pid, before, cmd):
    """Review a claim edit and a newly selected direction as one proposed change.

    Keep the original observation bytes separate from the author's reading
    of what applies here. Selecting an already captured record must never
    refresh all its other uses as a side effect of a local edit.
    """
    strict(cmd, ("op", "ref", "values", "selection"))
    ref = cmd["ref"]
    require(
        ref.startswith("claim:") and ref[6:] in before["claims"],
        "Choose an existing claim.",
    )
    pick = cmd["selection"]
    strict(pick, ("kind", "key", "basis", "scope", "locator"))
    kind = pick["kind"]
    require(kind in ("decision", "journal"), "Choose a decision or researcher entry.")
    key = source_key(kind, identifier(pick["key"]))
    require(
        key not in before["evidence"],
        "Already selected. Use the saved record or review it in Core first.",
    )
    application = text(pick["scope"], required=True)
    revised, selected, files = bind(
        core,
        pid,
        before,
        {**pick, "op": "bind", "role": "context"},
    )
    require(selected == "source:" + key, "Review the selected source again.")
    require(isinstance(cmd["values"], dict), "Check the proposed fields.")
    values = dict(cmd["values"])
    # Existing links can be revised in the same preview, never silently dropped.
    previous = before["claims"][ref[6:]].get("directions", {})
    links = values.get("directions", previous)
    require(
        isinstance(links, dict) and key not in links, "Check the selected direction."
    )
    values["directions"] = {**links, key: application}
    result, focus = edit(revised, {"op": "edit", "ref": ref, "values": values})
    return result, focus, files


def bind(core, pid, before, cmd):
    """Reread on both preview and apply. Capture the final retrieval time only."""
    strict(
        cmd,
        (
            "op",
            "kind",
            "key",
            "basis",
            "verification_sha256",
            "scope",
            "locator",
            "role",
            "use_limit",
            "claim",
            "observation_locator",
        ),
    )
    require(pid, "Connect a real Core project when creating this paper.")
    kind, key = cmd["kind"], cmd["key"]
    role = cmd["role"]
    require(role in ROLES, "Choose how to use this source.")
    scope = text(cmd["scope"], required=True)
    locator = text(cmd["locator"], required=True)
    limit = text(cmd.get("use_limit", ""))
    sources, verification = core.bundle(pid, kind, key)
    require(
        {s.row["id"]: sha(s.raw) for s in sources} == cmd["basis"]
        and (verification or {}).get("sha256") == cmd.get("verification_sha256"),
        "Core changed after inspection. Reopen the record and review it again.",
    )
    record = deepcopy(before)
    files = {}
    journal = None
    evidence = record["evidence"]
    for source in sources:
        s = source.row
        sid = s["id"]
        ref = source_key(source.kind, sid)
        digest = sha(source.raw)
        entry = evidence.get(ref)
        dependency = source is not sources[-1]
        if entry and dependency:
            require(
                entry.get("captured_sha256") == digest,
                "The journal changed. Review and update the journal first.",
            )
            journal = ref
            continue
        path = f"core/{digest}.json"
        spec = {"kind": source.kind}
        if source.kind == "claim":
            spec.update(
                journal=journal,
                journal_sha256=evidence[journal]["captured_sha256"],
                scope_revision=s.get("scope_revision", 0),
                use_limit=limit,
            )
            if verification and verification.get("sha256"):
                spec["verification_sha256"] = verification["sha256"]
        if source.kind == "observation":
            lid = cmd.get("observation_locator")
            locators = s.get("locators", [])
            require(
                not locators or any(t["id"] == lid for t in locators),
                "Select the exact observation locator.",
            )
            if lid:
                spec["locator_id"] = lid
        item = {
            "path": path,
            "label": title(source.kind, s)[:200],
            "source_id": sid,
            "retrieved_at": source.fetched,
            "captured_sha256": digest,
            "origin": core.origin,
            "scope": ("Origin of the selected Core claim." if dependency else scope),
            "role": "context" if dependency else role,
            "locator": "Journal entry " + sid if dependency else locator,
            "snapshot": spec,
            "revision": s.get("updated_at") or s.get("created_at") or digest,
        }
        if entry:
            item["label"] = entry.get("label") or item["label"]
            if entry.get("captured_sha256") == digest and entry.get("snapshot") == spec:
                item["retrieved_at"] = entry["retrieved_at"]
        evidence[ref] = item
        files[path] = source.raw
        if source.kind == "journal":
            journal = ref
    claim = cmd.get("claim")
    if claim:
        target = record["claims"].get(identifier(claim))
        require(target is not None, "The selected claim has moved.")
        refs = record["plan"]["claim_sources"].setdefault(claim, [])
        if ref not in refs:
            refs.append(ref)
        target.setdefault("relations", {})[ref] = role
    require(before != record, "This selection is already up to date.")
    return record, "source:" + ref, files


def selected(packet, record, key):
    """Inspect only an evidence file explicitly declared in the record."""
    item = record["evidence"].get(identifier(key))
    require(item, "Unknown source.")
    path = inside(
        packet.parent / "research" if item.get("local_note") else packet,
        item.get("path", "basis.md"),
    )
    if not item.get("snapshot"):
        require(
            path.suffix.lower() in (".txt", ".md")
            and path.stat().st_size <= 2 * 1024 * 1024,
            "This source is available by locator only.",
        )
        return {
            "kind": "local",
            "fields": {"content": path.read_text(encoding="utf-8")},
            "label": item.get("label", key),
        }
    path = inside(packet.parent / "research", item["path"])
    data = read_json(path)
    return {
        "kind": item["snapshot"]["kind"],
        "status": signal(item["snapshot"]["kind"], data),
        "label": item["label"],
        "retrieved_at": item.get("retrieved_at"),
        "sha256": sha(path.read_bytes()),
        "fields": details(item["snapshot"]["kind"], data),
    }


def recheck(core, pid, record, nodes, keys=None):
    """Recheck selected IDs directly. Never rewrite an older binding."""
    result = []
    for ref, item in record["evidence"].items():
        if keys is not None and ref not in keys:
            continue
        if not item.get("origin"):
            continue
        spec = item["snapshot"]
        check = {
            "ref": "source:" + ref,
            "basis": binding(item),
            "id": item["source_id"],
            "label": item["label"],
            "observed_at": now(),
        }
        try:
            require(
                core.origin == item["origin"], "Reconnect the original Core endpoint."
            )
            record_now = core.fetch(pid, spec["kind"], item["source_id"])
            check["standing"] = signal(spec["kind"], record_now.row)
            check["successor"] = record_now.row.get("superseded_by")
            check["sha256"] = sha(record_now.raw)
            changed = check["sha256"] != item["captured_sha256"]
            if spec["kind"] == "claim":
                raw, _ = core.verification(pid, item["source_id"], record_now.row)
                changed = changed or sha(raw) != spec.get("verification_sha256")
            check["status"] = "changed" if changed else "current"
        except (Unavailable, ValueError, KeyError, TypeError, AttributeError):
            check.update(
                status="unknown",
                message="Could not verify this record. Check the connection and the source.",
            )
        check["affected"] = sorted(_dependents(nodes, [check["ref"]]) - {check["ref"]})
        check["intents"] = _intent_names(check["affected"])
        result.append(check)
    return result


def remember(book, observations):
    """An older request finishing late cannot clear a newer observation."""
    cache = book.setdefault("source_checks", {})
    for item in observations:
        old = cache.get(item["basis"])
        if not old or old["observed_at"] <= item["observed_at"]:
            cache[item["basis"]] = item


def last_checks(book, record, nodes):
    """Recompute the consequences of a previous observation on today's edges."""
    result = []
    for key, item in record["evidence"].items():
        if not item.get("origin"):
            continue
        check = book.get("source_checks", {}).get(binding(item))
        if check:
            ref = "source:" + key
            affected = _dependents(nodes, [ref]) - {ref}
            result.append(
                {
                    **check,
                    "ref": ref,
                    "label": item["label"],
                    "affected": sorted(affected),
                    "intents": _intent_names(affected),
                }
            )
    return result


def semantic_digest(record):
    """The displayed source identity is byte-bound. Ignore a new observation timestamp."""
    r = deepcopy(record)
    for item in r["evidence"].values():
        if item.get("origin"):
            item.pop("retrieved_at", None)
    return sha(dump(r))


def direction_records(packet, before, after, directions, incoming=None):
    """Read only the selected instructions. Reopen the original bytes on History.

    A replacement of one saved entry can change its contents while retaining
    its identifier. In that case include both readings in the comparison.
    """
    result = {}
    for item in directions:
        ref = item["source"]
        event = result.setdefault(ref, {})
        for when, record in (("before", before), ("after", after)):
            if when not in item or when in event:
                continue
            source = record["evidence"][ref[7:]]
            digest = source["captured_sha256"]
            path = source["path"]
            raw = (incoming or {}).get(path)
            if raw is None:
                raw = inside(packet.parent / "research", path).read_bytes()
            require(
                sha(raw) == digest,
                "The recorded direction differs from its saved copy.",
            )
            info = {
                "source_id": source["source_id"],
                "locator": source["locator"],
                "sha256": digest,
            }
            if source.get("local_note"):
                info.update(kind="local", content=raw.decode("utf-8"))
            else:
                kind = source["snapshot"]["kind"]
                data = parse(raw)
                info.update(
                    kind=kind,
                    state=signal(kind, data),
                    recorded_by=data.get(
                        "decided_by" if kind == "decision" else "source"
                    ),
                    recorded_at=data.get("updated_at") or data.get("created_at"),
                    **{
                        k: data[k]
                        for k in (
                            "chosen",
                            "verbatim_input",
                            "content",
                            "rationale",
                            "superseded_by",
                        )
                        if data.get(k)
                    },
                )
            event[when] = info
    for event in result.values():
        if event.get("after") == event.get("before"):
            event.pop("before")
    return result


def observations(book, nodes, relevant):
    """Save scoped warnings, never a new network read or a new approval."""
    result = {}
    for ref, node in nodes.items():
        if ref not in relevant or not ref.startswith("source:"):
            continue
        item = node["content"]
        check = (
            book.get("source_checks", {}).get(binding(item))
            if item.get("origin")
            else None
        )
        notices = {
            key: item[key]
            for key in ("locator", "scope", "source_id", "revision")
            if item.get(key)
        }
        if item.get("snapshot", {}).get("use_limit"):
            notices["use_limit"] = item["snapshot"]["use_limit"]
        if check:
            notices["last_check"] = {
                k: check[k]
                for k in ("status", "standing", "successor", "sha256", "message")
                if k in check
            }
        if node.get("standing"):
            notices["standing"] = node["standing"]
        if node["gaps"]:
            notices["gaps"] = list(node["gaps"])
        if notices:
            result[ref] = notices
    return result
