"""One private V0 record projected into a reader path and a dependency map.

No natural-language instructions are executed. Every link is supplied by the
editor. An observed Desk request, a technical freeze and a disposition are
different records with different authority.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from .checks import _ids, _string
from .core_snapshot import binding
from .graph import (
    _bundle,
    _dependents,
    _intent_names,
    _target,
    delta,
    exhibit_changes,
    placement_effects,
    project,
)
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
from .workspace import Session, request_heads


def _current(s):
    s.current()
    record = read_json(s.root / "packet/record.json")
    nodes = project(
        record, read_json(s.root / "manifest.json"), packet=s.root / "packet"
    )
    return record, nodes


def _validate_routes(routes, nodes, events):
    by_id = {e["id"]: e for e in events if e["kind"] == "request"}
    heads = request_heads(events)
    for name, route in routes.items():
        require(
            name in by_id,
            "unknown Desk request event",
        )
        data = by_id[name]["payload"]
        if heads[data["request_id"]]["id"] != name or data["event"] == "resolved":
            continue
        require(
            route.get("layer") in ("science", "structure", "expression", "no_change"),
            "unknown feedback layer",
        )
        if data["category"] in ("C", "D"):
            require(
                route["layer"] in ("science", "structure"),
                "a scientific or disputed request cannot become a wording edit",
            )
        if data["category"] == "N":
            require(
                route["layer"] == "no_change",
                "a no-change request cannot authorize edits",
            )
        _string(route.get("reason"), "routing reason")
        targets = _ids(route, "targets")
        require(targets and set(targets) <= nodes.keys(), "unknown feedback target")
        require(
            all(_compatible(route["layer"], t) for t in targets),
            "feedback belongs at a different layer",
        )


def route(s, event_id, layer, targets, reason, proposal=None):
    """Attach a request to the exact current plan, without modifying a packet."""
    _, nodes = _current(s)
    event = s.by_id.get(event_id)
    require(
        event
        and event["kind"] == "request"
        and event["round_id"] == s.context["round_id"],
        "select a current Desk request event",
    )
    data = event["payload"]
    require(
        request_heads(s.events)[data["request_id"]] == event
        and data["event"] != "resolved",
        "request changed or resolved",
    )
    value = {
        "layer": layer,
        "targets": targets,
        "reason": reason,
        "proposal": proposal,
        "context": dict(s.context),
        "request_sha256": sha(dump(event)),
    }
    _validate_routes({event_id: value}, nodes, s.events)
    entries = s.state.setdefault("feedback_routes", {})
    if event_id in entries:
        require(
            entries[event_id] == value,
            "feedback route already recorded. Clarify in Desk.",
        )
    artifact(s.root, f"routes/{identifier(event_id)}.json", dump(value))
    entries[event_id] = value
    s.current()
    atomic(s.workspace / "ledger.json", dump(s.state))
    return value


def _routes(session, nodes):
    """Use exact Desk event IDs. Never infer the route from a collaborator's prose."""
    local = session.state.get("feedback_routes", {})
    routes = {}
    for event_id, value in local.items():
        rid = identifier(value["context"]["round_id"])
        receipt = inside(
            session.workspace, f"rounds/{rid}/routes/{identifier(event_id)}.json"
        )
        require(
            event_id in session.by_id
            and read_json(receipt) == value
            and value["request_sha256"] == sha(dump(session.by_id[event_id]))
            and session.by_id[event_id]["round_id"] == value["context"]["round_id"],
            "routed request changed",
        )
        if value["context"] == session.context:
            routes[event_id] = value
    _validate_routes(routes, nodes, session.events)
    heads = request_heads(session.events)
    result = []
    for event in heads.values():
        data = event["payload"]
        if data["event"] == "resolved":
            continue
        route = routes.get(event["id"], {})
        prior = local.get(event["id"], {})
        historical = not route and bool(prior)
        if (
            historical
            and prior["layer"] in ("science", "structure")
            and set(prior["targets"]) <= nodes.keys()
        ):
            # The hold survives a pivot. A previous route never grants an edit.
            route = prior
        layer = route.get("layer", "unassigned")
        targets = route.get("targets", [])
        result.append(
            {
                "event_id": event["id"],
                "round_id": event["round_id"],
                "request_id": data["request_id"],
                "category": data["category"],
                "summary": data["summary"],
                "sources": data["sources"],
                "layer": layer,
                "prior_round": historical,
                "targets": targets,
                "affected": sorted(_dependents(nodes, targets)),
                "proposal": route.get("proposal"),
                "reason": route.get("reason"),
            }
        )
    return result


def trace_changes(s, event_ids, after, files):
    """Attribute a working plan edit without implying agreement or resolution."""
    before = read_json(s.root / "packet/record.json")
    prior = read_json(s.root / "manifest.json")
    nodes = project(before, prior)
    report = delta(before, prior, after, files)
    requests = {r["event_id"]: r for r in _routes(s, nodes)}
    require(len(set(event_ids)) == len(event_ids), "duplicate feedback event")
    traces = []
    for key in event_ids:
        request = requests.get(key)
        require(
            request
            and request["layer"] in ("science", "structure")
            and request["round_id"] == s.context["round_id"],
            "supply a current open technical or structural route",
        )
        linked = sorted(set(request["affected"]) & set(report["changed"]))
        require(linked, "feedback does not reach any changed plan item")
        traces.append(
            {
                "event_id": key,
                "layer": request["layer"],
                "targets": request["targets"],
                "request_sha256": sha(dump(s.by_id[key])),
                "linked_edits": linked,
            }
        )
    return traces


def _compatible(layer, target):
    if layer == "science":
        return target == "question" or target.startswith(
            ("claim:", "source:", "example:", "term:")
        )
    if layer == "structure":
        return target == "spine" or target.startswith(("section:", "paragraph:"))
    if layer == "expression":
        return target.startswith("intent:")
    return layer == "no_change"


def _evidence_ids(bundle):
    return sorted(k.split(":", 1)[1] for k in bundle if k.startswith("source:"))


def _reviewed(s, nodes):
    """Only the latest decision for an exact, uninterrupted basis can carry forward."""
    prior = {}
    valid_rounds = {r["context"]["round_id"]: r["context"] for r in s.state["rounds"]}
    seen = set()
    affected_after = defaultdict(set)
    order = {rid: i for i, rid in enumerate(valid_rounds)}
    for change in s.state["debt"]:
        at = change.get("detected_in", change["round_id"])
        for intent in change["intents"]:
            affected_after[intent].add(order[at])
            if "detected_in" not in change and change.get("cleared_in"):
                affected_after[intent].add(order[change["cleared_in"]])
    for review in s.state.get("technical_decisions", []):
        require(
            valid_rounds.get(review["context"]["round_id"]) == review["context"],
            "technical decision belongs to a different snapshot",
        )
        require(
            review["id"] not in seen and review["id"] not in s.by_id,
            "duplicate technical decision",
        )
        seen.add(review["id"])
        check_receipt(s, "technical", review)
        for ref in review.get("invalidates", []):
            prior.pop(ref, None)
        for ref in review["fingerprints"]:
            prior[ref] = review
    valid = {}
    interrupted = {}
    for i, meta in enumerate(s.state["rounds"]):
        for ref in meta.get("changed_plan_refs", []):
            interrupted[ref] = i
    previous_order = None
    for ref, node in nodes.items():
        if ref in prior:
            review = prior[ref]
            selected = order[review["context"]["round_id"]]
            name = node["content"].get("intent_id")
            if interrupted.get(ref, -1) > selected or any(
                i > selected for i in affected_after[name] | affected_after["*"]
            ):
                continue
            if review["outcome"] != "freeze":
                continue
            basis = nodes
            if "order_basis" not in review:
                # Verify historical decisions against their exact adjacency
                # semantics. Never reinterpret or rewrite an earlier approval.
                if previous_order is None:
                    previous_order = project(
                        read_json(s.root / "packet/record.json"),
                        read_json(s.root / "manifest.json"),
                        versioned_order=True,
                    )
                basis = previous_order
            if review["fingerprints"][ref] == _fingerprint(s, basis, ref):
                valid[ref] = review["id"]
    return valid


def check_receipt(s, kind, item):
    rid = identifier(item["context"]["round_id"])
    name = identifier(item["id"])
    path = inside(s.workspace, f"rounds/{rid}/{kind}/{name}.json")
    require(read_json(path) == item, f"{kind} receipt changed")


def store_receipt(s, kind, item):
    require(
        item["id"] not in s.by_id
        and all(
            d["id"] != item["id"]
            for group in ("technical_decisions", "wording_decisions")
            for d in s.state.get(group, [])
        ),
        "decision ID collision",
    )
    s.current()
    path = f"{kind}/{identifier(item['id'])}.json"
    prior = inside(s.root, path)
    if prior.exists():
        item["recorded_at"] = read_json(prior)["recorded_at"]
    artifact(s.root, path, dump(item))
    s.current()
    s.state.setdefault(f"{kind}_decisions", []).append(item)
    atomic(s.workspace / "ledger.json", dump(s.state))
    return item


def _fingerprint(s, nodes, ref):
    return sha(
        dump(
            {
                "paper_id": s.context["paper_id"],
                "project_id": s.context["project_id"],
                "rules": s.meta["rules"],
                "bundle": {k: v["digest"] for k, v in _bundle(nodes, ref).items()},
            }
        )
    )


def _blocked(s, nodes, routes, ref, selecting=()):
    basis = _bundle(nodes, ref)
    result = [f"{key} · {gap}" for key, dep in basis.items() for gap in dep["gaps"]]
    checks = s.state.get("research", {}).get("source_checks", {})
    for key, dep in basis.items():
        if checks and key.startswith("source:") and dep["content"].get("origin"):
            check = checks.get(binding(dep["content"]))
            if check and check["status"] != "current":
                result.append(f"{key} · Inspect source currency in Core.")
    result.extend(
        "Review Desk event " + item["event_id"]
        for item in routes
        if (item["layer"] in ("science", "structure") and ref in item["affected"])
        or (item["layer"] == "unassigned" and item["category"] in ("C", "D"))
    )
    opened = set()
    for review in s.state.get("technical_decisions", []):
        if review["outcome"] == "reopen":
            opened.update(review["fingerprints"])
        else:
            opened.difference_update(review["fingerprints"])
    for key in sorted((opened & basis.keys()) - set(selecting)):
        result.append(f"Revisit the reopened decision on {key}.")
    names = {*_intent_names(basis), "*"}
    if any(
        not d.get("cleared_in") and set(d["intents"]) & names for d in s.state["debt"]
    ):
        result.append("Review open reconciliation debt.")
    return result


def check_edit_scope(s, record, selected, requests):
    """An optional plan constrains revision. It never grants the right to edit."""
    if "plan" not in record:
        require(
            not s.state.get("technical_decisions"),
            "restore the technical plan before editing",
        )
        return
    view = overview(s)
    nodes = view["nodes"]
    chosen = {
        ref
        for ref, node in nodes.items()
        if ref.startswith("intent:") and node["content"]["intent_id"] in selected
    }
    require(len(chosen) == len(selected), "choose active planned intents")
    require(
        all(nodes[ref]["decision"] and not nodes[ref]["review"] for ref in chosen),
        "review the affected technical scope before editing",
    )
    # A resolved request can still be the parent of a separately authorized
    # delivery. Its original routing remains bound to the same admission.
    routes = s.state.get("feedback_routes", {})
    permitted = set()
    for event in requests:
        item = routes.get(event)
        require(
            item
            and item["layer"] == "expression"
            and item["context"] == s.context
            and item["request_sha256"] == sha(dump(s.by_id[event])),
            "route the request to an exact wording target first",
        )
        require(
            set(item["targets"]) & chosen, "a request has no selected wording target"
        )
        permitted.update(item["targets"])
    require(chosen <= permitted, "edit exceeds the routed wording scope")
    return {k: nodes[k]["decision"] for k in sorted(chosen)}


def _compare(base, meta, packet, record, files, rules):
    """Include changed annotated prose even if the upstream plan was untouched."""
    from .checks import check_document
    from .workflow import base_record
    from .workspace import source_name

    old = read_json(base / "packet/record.json")
    prior = read_json(base / "manifest.json")
    manuscript = meta["manuscript"]
    selected = source_name(packet)
    edited = []
    if manuscript and manuscript == selected and prior[manuscript] != files[manuscript]:
        checked = check_document(
            inside(packet, manuscript).read_bytes().decode(),
            base_record(record),
            filename=manuscript,
            baseline=inside(base / "packet", manuscript).read_bytes().decode(),
        )
        edited = checked["impacted"]
    result = delta(old, prior, record, files, edited=edited)
    protected = exhibit_changes(
        old,
        prior,
        record,
        files,
        context=meta["context"],
        packets=(base / "packet", packet),
    )
    affected = placement_effects(old, prior, protected)
    result["impacted_intents"] = sorted(set(result["impacted_intents"]) | affected)
    result["unaffected_intents"] = sorted(set(result["unaffected_intents"]) - affected)
    changed = {entry["id"] for entry in protected}
    result.update(
        from_round=meta["context"]["round_id"],
        rules_changed=rules != meta["rules"],
        manuscript_changed=manuscript != selected,
        protected_changes=protected,
        unchanged_protected=[
            item.get("label", key)
            for key, item in old.get("exhibits", {}).items()
            if item.get("protected")
            and prior.get(item.get("path"))
            and key not in changed
        ],
    )
    if result["rules_changed"] or result["manuscript_changed"]:
        result["impacted_intents"] = sorted(
            set(result["impacted_intents"] + result["unaffected_intents"])
        )
        result["unaffected_intents"] = []
    return result


def working(ws, *, since=None):
    """Explore the working outline without changing the ledger or creating a round."""
    with ws._lock() as (config, state):
        session = Session(ws.path, config, state) if state["rounds"] else None
        require(session or since is None, "no earlier round")
        packet = Path(session.meta["source"]) if session else ws.path / "packet"
        files = manifest(packet)
        record = read_json(inside(packet, "record.json"))
        nodes = project(record, files, packet=packet)
        changes = None
        rules = sha(inside(ws.path, "CURRENT.md").read_bytes())
        if session:
            base, meta = session.frozen(since or session.context["round_id"])
            changes = _compare(base, meta, packet, record, files, rules)
        # Unfrozen work never inherits author decisions or pretends to be a
        # current Desk handoff. Revisit the frozen map to inspect open feedback.
        for ref, node in nodes.items():
            if ref.startswith("intent:"):
                node["review"] = [
                    gap for n in _bundle(nodes, ref).values() for gap in n["gaps"]
                ]
                node["decision"] = None
        require(
            files == manifest(packet)
            and rules == sha(inside(ws.path, "CURRENT.md").read_bytes()),
            "working plan moved",
        )
        return {
            "context": {
                **config,
                "round_id": "working",
                "manifest_sha256": sha(dump(files)),
            },
            "nodes": nodes,
            "order": list(nodes),
            "changes": changes,
            "planning_only": True,
            "working": True,
            "manuscript_issues": [],
            "feedback": [],
            "feedback_history": [],
            "plan_edits": [],
            "open_debt": [],
            "technical_decisions": [],
            "exhibit_reviews": [],
            "style": record.get("style", ""),
            "illustrative": record.get("example_only") is True,
        }


def overview(s, *, since=None):
    record, nodes = _current(s)
    requests = _routes(s, nodes)
    closed = {}
    for event in s.events:
        if event["kind"] != "request" or event["payload"]["event"] != "resolved":
            continue
        data = event["payload"]
        resolution = s.by_id.get(data["resolution_ref"])
        require(
            resolution
            and resolution["kind"] == "disposition"
            and data["request_id"] in resolution["payload"]["request_ids"],
            "invalid feedback resolution",
        )
        closed[data["previous"]] = {
            k: resolution["payload"][k] for k in ("outcome", "reason", "decision_id")
        }
    reviewed = _reviewed(s, nodes)
    changes = None
    if since is not None:
        old, meta = s.frozen(since)
        changes = _compare(
            old,
            meta,
            s.root / "packet",
            record,
            read_json(s.root / "manifest.json"),
            s.meta["rules"],
        )
        s.frozen(since)
    for ref, node in nodes.items():
        node["review"] = _blocked(s, nodes, requests, ref)
        if record.get("core_bindings") or s.context.get("core_project_id"):
            node["review"].append(
                "Verify live Core bindings outside this offline profile."
            )
        node["decision"] = reviewed.get(ref)
    if s.meta["manuscript"] is None:
        from .draft import annotate, compare_selections

        annotate(s, nodes)
        if since is not None and meta["manuscript"] is None:
            changes["wording"] = compare_selections(s, nodes, since)
    else:
        from .workflow import check

        result = check(s)
        if not result["issues"]:
            for sentence in result["sentences"]:
                ref = _target(sentence)
                if ref in nodes:
                    nodes[ref]["manuscript_text"] = sentence["visible"]
    s.current()
    return {
        "context": dict(s.context),
        "nodes": nodes,
        "order": list(nodes),
        "changes": changes,
        "planning_only": s.meta["manuscript"] is None,
        "manuscript_issues": [] if s.meta["manuscript"] is None else result["issues"],
        "feedback": requests,
        "plan_edits": [
            {"round_id": r["context"]["round_id"], **link}
            for r in s.state["rounds"]
            for link in r.get("plan_edits", [])
        ],
        "feedback_history": [
            {
                "event_id": event_id,
                "request": s.by_id[event_id]["payload"],
                "decision": closed.get(event_id),
                **value,
            }
            for event_id, value in s.state.get("feedback_routes", {}).items()
            if all(r["event_id"] != event_id for r in requests)
        ],
        "style": record.get("style", ""),
        "open_debt": [d for d in s.state["debt"] if not d.get("cleared_in")],
        "technical_decisions": s.state.get("technical_decisions", []),
        "exhibit_reviews": [
            {"round_id": r["context"]["round_id"], **r["exhibit_review"]}
            for r in s.state["rounds"]
            if r.get("exhibit_review")
        ],
        "rules_sha256": s.meta["rules"],
        "illustrative": record.get("example_only") is True,
    }


def _references(refs, targets):
    require(refs and len(set(refs)) == len(refs), "choose distinct technical items")
    return list(refs) if targets else ["intent:" + name for name in refs]


def scope(s, refs, *, targets=False):
    record, nodes = _current(s)
    _reviewed(s, nodes)
    routes = _routes(s, nodes)
    selected = _references(refs, targets)
    bundle = {}
    fingerprints = {}
    blockers = []
    if record.get("core_bindings") or s.context.get("core_project_id"):
        blockers.append("Verify live Core bindings outside this offline profile.")
    for ref in selected:
        require(ref in nodes, "choose a current target or intent@version")
        bundle.update(_bundle(nodes, ref))
        fingerprints[ref] = _fingerprint(s, nodes, ref)
        blockers.extend(_blocked(s, nodes, routes, ref, selected))
    downstream = sorted(_dependents(nodes, fingerprints))
    view = {
        "context": dict(s.context),
        "nodes": bundle,
        "fingerprints": fingerprints,
        "reopen_would_affect": downstream,
        "feedback": [
            r
            for r in routes
            if set(r["affected"]) & fingerprints.keys() or r["layer"] == "unassigned"
        ],
        "prior_decisions": [
            r["id"]
            for r in s.state.get("technical_decisions", [])
            if (r["fingerprints"].keys() | set(r.get("invalidates", [])))
            & set(downstream)
        ],
        "blockers": sorted(set(blockers)),
    }
    return {**view, "scope_sha256": sha(dump(view))}


def decide(s, decision_id, refs, expected, actor, reason, outcome, *, targets=False):
    require(outcome in ("freeze", "reopen"), "choose freeze or reopen")
    records = s.state.setdefault("technical_decisions", [])
    prior = next((r for r in records if r["id"] == decision_id), None)
    if prior is not None:
        s.current()
        check_receipt(s, "technical", prior)
        require(
            prior["context"] == s.context
            and prior["actor"] == actor
            and prior["reason"] == reason
            and prior["outcome"] == outcome
            and prior["scope_sha256"] == expected
            and len(refs) == len(prior["fingerprints"])
            and set(_references(refs, targets)) == prior["fingerprints"].keys(),
            "technical decision ID collision",
        )
        return prior
    view = scope(s, refs, targets=targets)
    require(
        expected == view["scope_sha256"], "scope changed. Review the current bundle."
    )
    require(
        outcome == "reopen" or not view["blockers"],
        "resolve the affected review items first",
    )
    require(
        actor.strip() and reason.strip(),
        "record the researcher's attribution and reason",
    )
    decision = {
        "id": identifier(decision_id),
        "context": dict(s.context),
        "actor": actor,
        "reason": reason,
        "outcome": outcome,
        "fingerprints": view["fingerprints"],
        "order_basis": "stable-intent-id",
        "invalidates": view["reopen_would_affect"] if outcome == "reopen" else [],
        "scope_sha256": expected,
        "recorded_at": datetime.now(UTC).isoformat(),
    }
    return store_receipt(s, "technical", decision)


def brief(s, name):
    """One read-only writing brief. No generation, acceptance or publication."""
    view = overview(s)
    ref = "intent:" + name
    nodes = view["nodes"]
    require(
        ref in nodes and ref.startswith("intent:"), "choose a current intent@version"
    )
    target = nodes[ref]
    require(
        target["decision"] and not target["review"],
        "technical decision missing, stale or under review",
    )
    context = _bundle(nodes, ref)
    paragraph = next(k for k in target["depends_on"] if k.startswith("paragraph:"))
    sequence = [
        {
            "intent": k[7:],
            "purpose": v["label"],
            **({"manuscript": v["manuscript_text"]} if "manuscript_text" in v else {}),
            **(
                {"candidate": v["wording"]["text"]}
                if v.get("wording", {}).get("current")
                else {}
            ),
        }
        for k, v in nodes.items()
        if k.startswith("intent:") and paragraph in v["depends_on"]
    ]
    pos = next(i for i, row in enumerate(sequence) if row["intent"] == name)
    paragraphs = [
        k
        for k in nodes
        if k.startswith("paragraph:")
        and any(d.startswith("section:") for d in nodes[k]["depends_on"])
    ]
    index = paragraphs.index(paragraph)
    before = nodes[paragraphs[index - 1]]["content"].get("takeaway") if index else None
    after = (
        nodes[paragraphs[index + 1]]["content"].get("reader_question")
        if index + 1 < len(paragraphs)
        else None
    )
    return {
        "context": view["context"],
        "target": name,
        "decision_id": target["decision"],
        "question": nodes["question"]["label"],
        "thesis": nodes["question"]["content"].get("thesis", ""),
        "spine": nodes.get("spine", {}).get("label", ""),
        "audience": nodes["question"]["content"]["audience"],
        "paragraph": nodes[paragraph]["content"],
        "intent": target["content"]["text"],
        "current_text": target.get("manuscript_text")
        or target.get("wording", {}).get("text"),
        "feedback": [r for r in view["feedback"] if ref in r["affected"]],
        "neighbors": {"before": sequence[:pos], "after": sequence[pos + 1 :]},
        "transition": {"previous_takeaway": before, "next_question": after},
        "outline": [n["label"] for k, n in nodes.items() if k.startswith("section:")],
        "evidence_use_ids": target["content"].get("evidence_use_ids", []),
        "context_source_ids": _evidence_ids(context),
        "obligations": {
            k: v for k, v in target["content"].items() if k not in ("text", "approval")
        },
        "basis": {k: v["content"] for k, v in context.items() if k != ref},
        "style": view["style"],
        "reader_advice": "Answer the reader's question in familiar terms. Explain an unfamiliar idea when it first matters. Keep qualifications that change the claim. A style suggestion may be declined.",
        "options": ["keep", "clarify", "reopen meaning"],
        "limits": "Planning context only. Inspect evidence and author permissions before supplying one sentence. Never change other text or artwork.",
    }
