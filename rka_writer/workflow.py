"""Writer operations on a locked session. Inputs are supplied, never generated."""

from pathlib import Path

from .checks import check_document, impact
from .io_utils import (
    artifact,
    atomic,
    dump,
    identifier,
    inside,
    manifest,
    read_json,
    require,
    sha,
)
from .workspace import request_heads, source_name


def key(item):
    return item["intent_id"], item["version"]


def intent(item):
    return {k: item[k] for k in ("intent_id", "version")}


def inputs(s):
    return _inputs(s.root, s.meta)


def _inputs(root, meta):
    packet = root / "packet"
    name = meta["manuscript"]
    require(name is not None, "planning round has no prose. Use map or brief.")
    return (
        name,
        inside(packet, name).read_bytes().decode(),
        read_json(packet / "record.json"),
    )


def base_record(record):
    remaps = record.get("remaps", [])
    retired = {key(i) for m in remaps for i in m["retired"]}
    new = {key(i) for m in remaps for i in m["retained_as"]}
    items = [
        dict(i, status="approved") if key(i) in retired else i
        for i in record["intents"]
        if key(i) not in new
    ]
    return dict(record, intents=items, remaps=[])


def check(s, candidate=None, *, reading_round=None):
    if reading_round is not None:
        s.current()
    name, base, record = inputs(s)
    if candidate is None:
        target = base
        result = check_document(base, base_record(record), filename=name)
    else:
        target = Path(candidate).read_bytes().decode()
        result = check_document(target, record, filename=name, baseline=base)
    result["source_sha256"] = sha(target.encode())
    if reading_round is not None:
        from .reading import comparison

        root, meta = s.frozen(reading_round)
        require(
            meta["manuscript"] == name, "reading round covers a different manuscript"
        )
        _, reading, old_record = _inputs(root, meta)
        result["reading_comparison"] = comparison(
            (root, meta, reading, base_record(old_record)),
            (s.root, s.meta, base, base_record(record)),
            target,
            result,
        )
        # A workspace lock serializes Writer, not edits from another application.
        s.frozen(reading_round)
        s.current()
    return result


def _file_dependents(record, changed):
    """Which original intent bindings referenced a changed packet file?"""
    for item in record["intents"]:
        for field, collection, default in (
            ("evidence_use_ids", "evidence", "basis.md"),
            ("exhibit_ids", "exhibits", None),
        ):
            for ref in item.get(field, []):
                path = record.get(collection, {}).get(ref, {}).get("path", default)
                if path and path in changed:
                    yield item["intent_id"]


def changes(s):
    """Surface manual and upstream changes. Never write an inferred approval."""
    from .graph import exhibit_changes, placement_effects

    source = Path(s.meta["source"])
    before = read_json(s.root / "manifest.json")
    after = manifest(source)
    changed = sorted(
        k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
    )
    rules_changed = (
        sha(inside(s.workspace, "CURRENT.md").read_bytes()) != s.meta["rules"]
    )
    latest = read_json(source / "record.json")
    name = s.meta["manuscript"]
    record = read_json(s.root / "packet/record.json")
    visual = exhibit_changes(
        record,
        before,
        latest,
        after,
        context=s.context,
        packets=(s.root / "packet", source),
    )
    placement = placement_effects(record, before, visual)
    selected = source_name(source)
    if name is None or selected != name:
        from .graph import delta

        report = delta(record, before, latest, after)
        impacted = sorted(set(report["impacted_intents"]) | placement)
        report["impacted_intents"] = impacted
        report["unaffected_intents"] = sorted(
            set(report["unaffected_intents"]) - placement
        )
        if rules_changed or selected != name:
            impacted = ["*"]
        return {
            "files": changed,
            "protected_changes": visual,
            "manual_edits": [],
            "rules_changed": rules_changed,
            "impacted": impacted,
            "issues": [],
            "plan": report,
            "needs_reconciliation": bool(changed or rules_changed),
        }
    name, base, record = inputs(s)
    result = check_document(
        inside(source, name).read_bytes().decode(),
        latest if name in changed else base_record(latest),
        filename=name,
        baseline=base,
    )
    affected = set(result["impacted"]) | set(impact(record, latest)) | placement
    planning = {}
    if "plan" in record or "plan" in latest:
        from .graph import delta

        planning = delta(
            record,
            before,
            latest,
            after,
            edited=result["impacted"] if name in changed else (),
        )
        affected.update(planning["impacted_intents"])
        planning["impacted_intents"] = sorted(
            set(planning["impacted_intents"]) | placement
        )
        planning["unaffected_intents"] = sorted(
            set(planning["unaffected_intents"]) - placement
        )
    affected.update(_file_dependents(record, set(changed)))
    if rules_changed or any(i["intent_id"] is None for i in result["issues"]):
        affected.update(i["intent_id"] for i in record["intents"])
    # Return a proposed alignment for the author, including unmatched
    # sentences. Never infer a new intent from their revised prose.
    old_rows = {key(row): row for row in check(s)["sentences"]}
    new_rows = {key(row): row for row in result["sentences"]}
    alignments = []
    for ident in sorted(set(old_rows) | set(new_rows)):
        old_row, new_row = old_rows.get(ident, {}), new_rows.get(ident, {})
        if old_row.get("text") != new_row.get("text") or old_row.get(
            "annotation"
        ) != new_row.get("annotation"):
            alignments.append(
                {
                    "intent_id": ident[0],
                    "version": ident[1],
                    "before": old_row.get("text"),
                    "after": new_row.get("text"),
                    "prior_intent": old_row.get("annotation"),
                    "proposed_intent": new_row.get("annotation"),
                }
            )
    return {
        **({"plan": planning} if planning else {}),
        "protected_changes": visual,
        "files": changed,
        "manual_edits": alignments,
        **(
            {"review_prompts": result["review_prompts"]}
            if result.get("review_prompts")
            else {}
        ),
        "rules_changed": rules_changed,
        "impacted": sorted(affected),
        "issues": result["issues"],
        "needs_reconciliation": bool(changed or rules_changed),
    }


def affected_since(old, meta, packet, rules, name, *, visual=None):
    """Carry unresolved human edits and upstream changes across a freeze."""
    prior = read_json(old / "manifest.json")
    require(
        sha((old / "manifest.json").read_bytes()) == meta["context"]["manifest_sha256"]
        and manifest(old / "packet") == prior,
        "prior base is corrupt; restore it before continuing",
    )
    current = manifest(packet)
    if meta["rules"] != sha(rules) or name != meta["manuscript"]:
        return ["*"]
    if prior == current:
        return []
    before = read_json(old / "packet/record.json")
    after = read_json(packet / "record.json")
    from .graph import exhibit_changes, placement_effects

    if visual is None:
        visual = exhibit_changes(
            before,
            prior,
            after,
            current,
            context=meta["context"],
            packets=(old / "packet", packet),
        )
    placement = placement_effects(before, prior, visual)
    if "plan" in before or "plan" in after:
        from .graph import delta

        projected = delta(before, prior, after, current)["impacted_intents"]
        if name is None:
            # A newly conceived intent has no previous wording to reconcile.
            known = {i["intent_id"] for i in before["intents"]}
            return sorted((set(projected) | placement) & known)
    else:
        projected = []
    affected = set(impact(before, after))
    affected.update(placement)
    affected.update(projected)
    if prior[name] != current[name]:
        result = check_document(
            (packet / name).read_bytes().decode(),
            base_record(after),
            filename=name,
            baseline=(old / "packet" / name).read_bytes().decode(),
        )
        if result["issues"] and any(i["intent_id"] is None for i in result["issues"]):
            return ["*"]
        affected.update(result["impacted"])
        if "plan" in before or "plan" in after:
            report = delta(before, prior, after, current, edited=result["impacted"])
            affected.update(report["impacted_intents"])
    changed = {
        p for p in prior.keys() | current.keys() if prior.get(p) != current.get(p)
    }
    affected.update(_file_dependents(before, changed))
    return sorted(affected)


def here(s, event_id, kind):
    e = s.by_id.get(event_id)
    require(
        e and e["kind"] == kind and e["round_id"] == s.context["round_id"],
        f"expected a current {kind} event: {event_id}",
    )
    return e


def active_requests(s, ids, editing=False):
    heads = request_heads(s.events)
    require(ids and len(set(ids)) == len(ids), "supply distinct request event IDs")
    requests = [here(s, rid, "request") for rid in ids]
    for event in requests:
        data = event["payload"]
        require(
            heads[data["request_id"]] == event and data["event"] != "resolved",
            "request changed or resolved; review the current event",
        )
        if editing:
            require(
                data["category"] in ("A", "B"),
                "request needs clarification or no change",
            )
        for decision in s.events:
            if decision["kind"] != "disposition" or decision["payload"][
                "outcome"
            ] not in ("accept", "reject", "no_change"):
                continue
            if (
                decision["round_id"] == s.context["round_id"]
                and data["request_id"] in decision["payload"]["request_ids"]
            ):
                doc = evidence(s, decision["payload"]["decision_record"])
                require(
                    event["id"] not in doc["decisions"][0]["request_events"],
                    "request already decided",
                )
    return [e["payload"]["request_id"] for e in requests]


def evidence(s, ref):
    path = inside(s.root, ref["path"])
    require(sha(path.read_bytes()) == ref["sha256"], "referenced file changed")
    return read_json(path)


def _check_conflicts(s, requests, exclusions):
    topics = {s.by_id[k]["payload"]["topic"] for k in requests}
    held = [
        e
        for e in request_heads(s.events).values()
        if e["payload"]["category"] in ("C", "D")
        and e["payload"]["event"] != "resolved"
    ]
    require(
        not any(e["payload"]["topic"] in topics for e in held),
        "unresolved issue on this topic",
    )
    require(
        isinstance(exclusions, dict)
        and set(exclusions) == {e["id"] for e in held}
        and all(
            isinstance(reason, str) and reason.strip() for reason in exclusions.values()
        ),
        "review intersecting open C/D items and record a reason for each unrelated event",
    )


def _admit_scope(s, selected, remaps):
    name, source, record = inputs(s)
    chosen = set(selected)
    require(chosen and len(chosen) == len(selected), "choose distinct intent IDs")
    # Retired keys in the base remain addressable until this specific remap.
    old = {key(i) for m in remaps for i in m["retired"]}
    new = {key(i) for m in remaps for i in m["retained_as"]}
    items = {key(i): i for i in record["intents"]}
    require(
        len(items) == len(record["intents"]) and not old & new,
        "duplicate or recycled intent",
    )
    require(
        len(new) == sum(len(m["retained_as"]) for m in remaps)
        and len(old) == sum(len(m["retired"]) for m in remaps),
        "overlapping remap",
    )
    result = check_document(source, base_record(record), filename=name)
    require(not result["issues"], f"base check failed: {result['issues'][:3]}")
    rows = {key(r): r for r in result["sentences"]}
    spans = {k: (r["start"], r["end"]) for k, r in rows.items() if k not in old}
    for m in remaps:
        src = [key(i) for i in m["retired"]]
        dst = [key(i) for i in m["retained_as"]]
        require(
            src
            and all(
                i in rows
                and items[i]["status"] == "retired"
                and not items[i].get("locked_text")
                for i in src
            )
            and all(i not in rows and i[0] in chosen for i in dst),
            "incomplete remap",
        )
        first = list(rows).index(src[0])
        require(
            list(rows)[first : first + len(src)] == src
            and len({rows[i]["paragraph_id"] for i in src}) == 1,
            "remap requires adjacent intents in one paragraph",
        )
        require(m["meaning"] in ("changed", "asserted_preserved"), "uncertain remap")
        if m["meaning"] == "changed":
            require(
                all(items[i]["decision_id"] == m["decision_id"] for i in dst),
                "semantic decision mismatch",
            )
        for i in dst:
            spans[i] = rows[src[0]]["comment_start"], rows[src[-1]]["end"]
    bindings = []
    for k, item in items.items():
        if k[0] not in chosen or k in old:
            continue
        require(
            k in spans and item["status"] == "approved" and not item.get("locked_text"),
            "unapproved or locked intent",
        )
        approval = record["approvals"][item["decision_id"]]
        target = f"{k[0]}@{k[1]}"
        # An asserted-preserved remap inherits exactly the approved old
        # propositions. It has no separate semantic approval of its own.
        inherited = next(
            (
                m
                for m in remaps
                if m["meaning"] == "asserted_preserved"
                and intent(item) in m["retained_as"]
            ),
            None,
        )
        targets = [target]
        if inherited:
            targets = [f"{r['intent_id']}@{r['version']}" for r in inherited["retired"]]
            require(
                all(
                    items[key(r)]["decision_id"] == item["decision_id"]
                    for r in inherited["retired"]
                ),
                "remap needs one approved source bundle",
            )
        approved = approval.get("targets", [approval.get("target")])
        require(
            approval["actor"].strip()
            and approval["locator"].strip()
            and approval["authority"] == "meaning_only"
            and isinstance(approved, list)
            and all(t in approved for t in targets),
            "approval must bind the exact intent version",
        )
        start, end = spans[k]
        span = source.encode()[start:end]
        offset = 0
        if source.encode().count(span) > 1 and k in rows:
            # Identical wording is common. Use the unique adjacent annotation
            # only as protected context so the native exact matcher can locate it.
            offset = start - rows[k]["comment_start"]
            span = source.encode()[start - offset : end]
        require(
            item.get("evidence_use_ids") and source.encode().count(span) == 1,
            "require a unique span and a declared basis",
        )
        for use in item.get("evidence_use_ids", []):
            ref = record["evidence"][use]
            require(
                ref["locator"].strip()
                and ref["scope"].strip()
                and ref["source_id"].strip()
                and inside(s.root / "packet", ref.get("path", "basis.md")).is_file(),
                "unresolved evidence use",
            )
        bindings.append(
            {
                "intent": intent(item),
                "decision_id": item["decision_id"],
                "paragraph_id": item.get("paragraph_id", record.get("paragraph_id")),
                "target": name,
                "original_sha256": sha(span),
                "editable_start": offset,
                "editable_end": len(span),
                "term_lock_ids": item.get("term_lock_ids", []),
                "evidence_use_ids": item.get("evidence_use_ids", []),
            }
        )
    require(
        {b["intent"]["intent_id"] for b in bindings} == chosen,
        "missing selected intent",
    )
    return bindings


def admission(s, event_id, requests, selected, exclusions=None):
    from .plan import check_edit_scope

    s.current()
    active_requests(s, requests, editing=True)
    _check_conflicts(s, requests, exclusions or {})
    _, _, record = inputs(s)
    require(
        not record.get("core_bindings") and not s.context.get("core_project_id"),
        "this offline profile cannot verify live Core state",
    )
    affected = (
        set(selected)
        | {"*"}
        | {r["intent_id"] for m in record.get("remaps", []) for r in m["retired"]}
    )
    require(
        not any(
            set(d["intents"]) & affected
            for d in s.state["debt"]
            if not d.get("cleared_in")
        ),
        "reconcile affected debt before admission",
    )
    remaps = record.get("remaps", [])
    technical = check_edit_scope(s, record, selected, requests)
    bindings = _admit_scope(s, selected, remaps)
    payload = {
        "record": {
            "path": "packet/record.json",
            "sha256": read_json(s.root / "manifest.json")["record.json"],
        },
        "bindings": bindings,
        "core_bindings": [],
        "remaps": remaps,
    }
    require(
        not any(
            e["kind"] == "admission"
            and e["round_id"] == s.context["round_id"]
            and e["id"] != event_id
            for e in s.events
        ),
        "one admitted edit bundle per round",
    )
    artifact(s.root, f"scope/{identifier(event_id)}.json", dump(exclusions or {}))
    if technical is not None:
        artifact(s.root, f"bindings/{event_id}.json", dump(technical))
    return s.emit("admission", event_id, requests, payload)


def _revalidate(s, admitted):
    s.current()
    active_requests(s, admitted["parents"], editing=True)
    _check_bindings(s, admitted)


def check_delivery_scope(s, preview_id):
    """Recheck the admitted scope after acceptance, even if Desk closed it."""
    s.current()
    event = here(s, preview_id, "preview")
    _check_bindings(s, here(s, event["parents"][0], "admission"))


def _check_bindings(s, admitted):
    from .plan import check_edit_scope

    _check_conflicts(
        s,
        admitted["parents"],
        read_json(inside(s.root, f"scope/{admitted['id']}.json")),
    )
    payload = admitted["payload"]
    record = evidence(s, payload["record"])
    selected = [b["intent"]["intent_id"] for b in payload["bindings"]]
    technical = check_edit_scope(s, record, selected, admitted["parents"])
    if technical is not None:
        require(
            technical == read_json(inside(s.root, f"bindings/{admitted['id']}.json")),
            "technical decision changed. Review the new scope before editing.",
        )
    affected = (
        set(selected)
        | {"*"}
        | {r["intent_id"] for m in payload["remaps"] for r in m["retired"]}
    )
    require(
        not any(
            set(d["intents"]) & affected
            for d in s.state["debt"]
            if not d.get("cleared_in")
        ),
        "unresolved debt",
    )
    require(
        record.get("remaps", []) == payload["remaps"]
        and not payload["core_bindings"]
        and _admit_scope(s, selected, payload["remaps"]) == payload["bindings"],
        "admission changed",
    )


def native_plan(s, admitted, replacements):
    """Compile an explicit, complete intent-to-text map into Suite plan v1."""
    _revalidate(s, admitted)
    name, source, record = inputs(s)
    rows = {key(r): r for r in check(s)["sentences"]}
    bindings = admitted["payload"]["bindings"]
    requested = {b["intent"]["intent_id"] for b in bindings}
    require(
        isinstance(replacements, dict) and set(replacements) == requested,
        "supply one replacement per admitted intent",
    )
    require(
        all(
            isinstance(t, str)
            and t.strip()
            and len(t.splitlines()) == 1
            and t == t.strip()
            for t in replacements.values()
        ),
        "each replacement must be one line of supplied wording",
    )
    edits = []
    sources = {}
    files = read_json(s.root / "manifest.json")
    groups = {}
    for b in bindings:
        groups.setdefault(b["original_sha256"], []).append(b)
    labels = {key(i): i.get("annotation", i["text"]) for i in record["intents"]}
    newline = "\r\n" if "\r\n" in source else "\n"
    for digest, group in groups.items():
        keys = [key(b["intent"]) for b in group]
        remap = next(
            (
                m
                for m in admitted["payload"]["remaps"]
                if [key(i) for i in m["retained_as"]] == keys
            ),
            None,
        )
        if remap:
            originals = [rows[key(i)] for i in remap["retired"]]
            start = originals[0]["comment_start"]
            end = originals[-1]["end"]
            lines = []
            for k in keys:
                annotation = f"writer-intent: {k[0]}@{k[1]} | {labels[k]}"
                require(
                    len(annotation.splitlines()) == 1 and "-->" not in annotation,
                    "invalid intent annotation",
                )
                lines.extend(
                    [
                        "% " + annotation
                        if name.endswith(".tex")
                        else "<!-- " + annotation + " -->",
                        replacements[k[0]],
                    ]
                )
            new = newline.join(lines)
        else:
            require(len(keys) == 1, "ambiguous edit mapping")
            row = rows[keys[0]]
            start = row["start"] - group[0]["editable_start"]
            end = row["end"]
            new = (
                source.encode()[start : row["start"]].decode()
                + replacements[keys[0][0]]
            )
        old = source.encode()[start:end]
        require(sha(old) == digest, "source span changed")
        refs = []
        for b in group:
            for use in b["evidence_use_ids"]:
                evidence_use = record["evidence"][use]
                path = evidence_use.get("path", "basis.md")
                sid = evidence_use["source_id"]
                ref = {
                    "path": path,
                    "sha256": files[path],
                    "locator": evidence_use["locator"],
                }
                require(
                    sources.setdefault(sid, ref) == ref, "conflicting source references"
                )
                if sid not in refs:
                    refs.append(sid)
        edits.append({"old": old.decode(), "new": new, "source_ids": refs})
    return {
        "version": 1,
        "sources": sources,
        "targets": [{"path": name, "base_sha256": files[name], "edits": edits}],
    }


def preview(s, event_id, admission_id, plan, suite):
    from .adapters import build_preview

    admitted = here(s, admission_id, "admission")
    _revalidate(s, admitted)
    require(
        not any(
            e["kind"] == "preview"
            and e["parents"] == [admission_id]
            and e["id"] != event_id
            for e in s.events
        ),
        "preview already recorded",
    )
    payload = build_preview(s.root, admitted, plan, suite)
    return s.emit("preview", event_id, [admission_id], payload)


def inspect_candidate(s, preview_id, suite, *, reading_round=None):
    from .adapters import verify_preview

    event = here(s, preview_id, "preview")
    admitted = here(s, event["parents"][0], "admission")
    _revalidate(s, admitted)
    verify_preview(s.root, admitted, event, suite)
    candidate = inside(s.root, "preview/candidate/" + s.meta["manuscript"])
    result = check(s, candidate, reading_round=reading_round)
    files = evidence(s, event["payload"]["candidate_manifest"])
    require(
        result["source_sha256"] == files[s.meta["manuscript"]],
        "candidate changed during comparison",
    )
    report = evidence(s, event["payload"]["raw_checks"])
    result["raw_blocking"] = report["blocking"]
    result["candidate_sha256"] = event["payload"]["candidate_manifest"]["sha256"]
    result["remaps"] = admitted["payload"]["remaps"]
    rec = inputs(s)[2]
    meanings = {key(i): i["text"] for i in rec["intents"]}
    result["remap_report"] = [
        {
            k: [dict(ref, text=meanings[key(ref)]) for ref in m[k]]
            for k in ("retired", "retained_as")
        }
        for m in result["remaps"]
    ]
    return result


def export_reader(s, preview_id, suite, reviewer):
    from .adapters import reader_index

    result = inspect_candidate(s, preview_id, suite)
    require(not result["issues"], "resolve structural issues before reader export")
    text = result["reader_text"]
    index = reader_index(text, reviewer)
    blind = inside(s.root, "blind")
    if blind.exists():
        require(
            all(
                p.name in {"reader.txt", "index.json"}
                and p.is_file()
                and not p.is_symlink()
                for p in blind.iterdir()
            ),
            "unexpected file in reader directory",
        )
    for name, data in (("reader.txt", text.encode()), ("index.json", dump(index))):
        artifact(s.root, "blind/" + name, data)
    preview_event = here(s, preview_id, "preview")
    info = {
        "snapshot_id": index["snapshot_id"],
        "snapshot_sha256": sha(text.encode()),
        "candidate_sha256": result["candidate_sha256"],
        "preview_sha256": sha(dump(preview_event)),
        "admission_sha256": sha(dump(s.by_id[preview_event["parents"][0]])),
    }
    mapping = []
    cursor = 0
    for row in result["sentences"]:
        start = text.index(row["visible"], cursor)
        cursor = start + len(row["visible"])
        blocks = [
            block["block_id"]
            for block in index["blocks"]
            if block["start_offset"] <= start and cursor <= block["end_offset"]
        ]
        require(len(blocks) == 1, "ambiguous reader mapping")
        mapping.append(
            {
                "intent": intent(row),
                "block_id": blocks[0],
                "reader_start": start,
                "reader_end": cursor,
                "source_start": row["start"],
                "source_end": row["end"],
            }
        )
    artifact(s.root, "private-map.json", dump(dict(info, sentences=mapping)))
    return info


def review(s, event_id, preview_id, report, suite, reviewer):
    info = export_reader(s, preview_id, suite, reviewer)
    require(
        all(report[k] == v for k, v in info.items()),
        "review is for a different edition",
    )
    require(
        not any(
            e["kind"] == "disposition" and preview_id in e["parents"] for e in s.events
        ),
        "reopen before adding a later review",
    )
    require(
        not any(
            e["kind"] == "review"
            and e["payload"]["run_id"] == report["run_id"]
            and e["id"] != event_id
            for e in s.events
        ),
        "review run already used",
    )
    index = read_json(s.root / "blind/index.json")
    blocks = {b["block_id"]: b["text"] for b in index["blocks"]}
    seen = set()
    for f in report["findings"]:
        quote = f["quote"]
        require(
            quote.strip()
            and blocks[f["block_id"]].count(quote) == 1
            and f["candidate_id"] not in seen,
            "ambiguous or missing reader anchor",
        )
        seen.add(f["candidate_id"])
    payload = {
        k: report[k] for k in ("run_id", "coverage", "findings", "verdict", "stop")
    }
    require(report["reader"].strip(), "missing reviewer identity")
    ref = artifact(s.root, f"reviews/{identifier(event_id)}.json", dump(report))
    snapshots = {
        k: info[k] for k in ("candidate_sha256", "snapshot_id", "snapshot_sha256")
    }
    return s.emit(
        "review", event_id, [preview_id], dict(payload, **snapshots, report=ref)
    )


def decision_scope(s, requests, preview_id, suite):
    """Describe exactly what can be decided. No outcome or actor is preselected."""
    s.current()
    reviews = []
    details = {}
    if preview_id:
        preview_event = here(s, preview_id, "preview")
        admission_event = here(s, preview_event["parents"][0], "admission")
        require(
            not requests or requests == admission_event["parents"],
            "partial selection needs a fresh preview",
        )
        requests = admission_event["parents"]
        result = inspect_candidate(s, preview_id, suite)
        reviews = [
            e
            for e in s.events
            if e["kind"] == "review" and e["parents"] == [preview_id]
        ]
        for e in reviews:
            original = evidence(s, e["payload"]["report"])
            require(
                all(original[k] == v for k, v in e["payload"].items() if k != "report")
                and original["preview_sha256"] == sha(dump(preview_event))
                and original["admission_sha256"] == sha(dump(admission_event))
                and e["payload"]["candidate_sha256"] == result["candidate_sha256"],
                "stale or conflicting review",
            )
        details = {
            "candidate_sha256": result["candidate_sha256"],
            "admission_sha256": sha(dump(admission_event)),
            "review_ids": [e["id"] for e in reviews],
            "review_digests": [sha(dump(e)) for e in reviews],
            "preview_sha256": sha(dump(preview_event)),
            "remaps": result["remaps"],
        }
    else:
        result = {}
    request_ids = active_requests(s, requests)
    scope = dict(
        s.context,
        request_ids=request_ids,
        request_events=requests,
        request_digests=[sha(dump(s.by_id[r])) for r in requests],
        rules_sha256=s.meta["rules"],
        preview_id=preview_id,
        **details,
    )
    return {
        "scope": scope,
        "requests": [s.by_id[r]["payload"] for r in requests],
        "diff": (s.root / "preview/changes.diff").read_bytes().decode()
        if preview_id
        else None,
        "issues": result.get("issues", []),
        "raw_blocking": result.get("raw_blocking"),
        "remap_report": result.get("remap_report", []),
        "reviews": [dict(id=e["id"], **e["payload"]) for e in reviews],
    }


def decision_form(view):
    """An incomplete form cannot be mistaken for an author's approval."""
    actions = [
        {
            "review_id": r["id"],
            "candidate_id": f["candidate_id"],
            "action": None,
            "reason": "",
        }
        for r in view["reviews"]
        for f in r["findings"]
    ]
    decision = dict(
        view["scope"], id="", outcome=None, reason="", finding_actions=actions
    )
    if decision["preview_id"]:
        decision["meaning_checked"] = False
    if decision.get("remaps"):
        decision["editor"] = ""
    return {"actor": "", "decisions": [decision]}


def decide(s, event_id, record, suite):
    """Import a single human decision. A client must supply explicit attribution."""
    require(
        record["actor"].strip() and len(record["decisions"]) == 1,
        "one attributed author decision required",
    )
    d = record["decisions"][0]
    if event_id in s.by_id:
        old = here(s, event_id, "disposition")
        require(
            evidence(s, old["payload"]["decision_record"]) == record,
            "decision replay differs",
        )
        return old
    require(d["reason"].strip(), "give a reason for this disposition")
    prev = d["preview_id"]
    view = decision_scope(s, d["request_events"], prev, suite)
    require(
        all(d[k] == v for k, v in view["scope"].items()),
        "decision is for another base, request, preview or review",
    )
    require(
        not any(
            e["kind"] == "disposition" and e["payload"]["decision_id"] == d["id"]
            for e in s.events
        ),
        "decision ID already used",
    )
    reviews = view["reviews"]
    actions = d["finding_actions"]
    findings = {(r["id"], f["candidate_id"]) for r in reviews for f in r["findings"]}
    require(
        len(actions) == len(findings)
        and {(a["review_id"], a["candidate_id"]) for a in actions} == findings,
        "record a disposition for every finding",
    )
    if d["outcome"] == "accept":
        require(
            prev and not view["issues"] and view["raw_blocking"] is False,
            "blocked or missing preview",
        )
        require(
            all(r["verdict"] not in ("changed", "undetermined") for r in reviews),
            "resolve changed or uncertain meaning in a new revision",
        )
        require(
            all(a["action"] in ("addressed", "declined") for a in actions),
            "unresolved review finding",
        )
        require(d.get("meaning_checked") is True, "record the author's meaning check")
        for remap in d["remaps"]:
            if remap["meaning"] == "asserted_preserved":
                require(
                    any(
                        r["verdict"] == "preserved"
                        and remap in evidence(s, r["report"]).get("audited_remaps", [])
                        and evidence(s, r["report"])["reader"] != d.get("editor")
                        for r in reviews
                    )
                    and d.get("editor", "").strip(),
                    "need an independent audit of this exact remap",
                )
    require(prev or not d.get("candidate_sha256"), "no candidate on request-only path")
    parents = [prev] + d["review_ids"] if prev else d["request_events"]
    payload = {
        "decision_id": d["id"],
        "request_ids": d["request_ids"],
        "outcome": d["outcome"],
        "reason": d["reason"],
        "finding_actions": actions,
    }
    if prev:
        payload["candidate_sha256"] = d["candidate_sha256"]
    payload["decision_record"] = artifact(
        s.root, f"decisions/{identifier(event_id)}.json", dump(record)
    )
    return s.emit("disposition", event_id, parents, payload)


def reconcile(s, actor, reason, ids):
    s.current()
    require(
        actor.strip() and reason.strip(),
        "name the author and reason for reconciliation",
    )
    if s.meta["manuscript"] is not None:
        require(not check(s)["issues"], "reconcile intent comments and meaning first")
    chosen = set(ids)
    require(chosen and len(ids) == len(chosen), "select distinct affected intents")
    debts = [
        d
        for d in s.state["debt"]
        if not d.get("cleared_in") and chosen.intersection(d["intents"])
    ]
    require(
        debts and all(d["round_id"] != s.context["round_id"] for d in debts),
        "freeze a new, reconciled round and name the affected intents",
    )
    for debt in debts:
        remaining = sorted(set(debt["intents"]) - chosen)
        if remaining:
            s.state["debt"].append({**debt, "intents": remaining})
            debt["intents"] = sorted(chosen.intersection(debt["intents"]))
        debt.update(
            cleared_in=s.context["round_id"], actor=actor, reason_resolved=reason
        )
    atomic(s.workspace / "ledger.json", dump(s.state))
    return debts
