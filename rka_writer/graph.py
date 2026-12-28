"""Materialize a dependency graph and exact deltas from a selected V0 packet."""

from __future__ import annotations

from collections import defaultdict
from graphlib import CycleError, TopologicalSorter

from . import core_snapshot
from .checks import _DEPENDENCIES, _ids, _intents, _string
from .io_utils import dump, identifier, require, sha

KINDS = {
    "evidence": "source",
    "claims": "claim",
    "examples": "example",
    "terms": "term",
    "exhibits": "exhibit",
}


def _target(item):
    return f"intent:{item['intent_id']}@{item['version']}"


def _section_data(record, plan):
    sections = plan.get("outline", [])
    require(isinstance(sections, list), "expected an ordered outline")
    ordered = {}
    places = {}
    for item in sections:
        sid = identifier(item["id"])
        require(sid not in ordered, "duplicate section in outline")
        ordered[sid] = item
        for pid in _ids(item, "paragraphs"):
            identifier(pid)
            require(pid not in places, "paragraph placed twice")
            places[pid] = sid
    paragraphs = dict(record.get("paragraphs", {}))
    default = record.get("paragraph_id")
    if default and default not in paragraphs and record.get("purpose"):
        paragraphs[default] = {
            "purpose": record["purpose"],
            "owner": record.get("owner"),
        }
    require(
        places.keys() <= paragraphs.keys(), "outline refers to an unknown paragraph"
    )
    return ordered, paragraphs, places


def project(record, files, *, packet=None, versioned_order=False):
    """Project the current record, keeping open branches visible during exploration."""
    plan = record.get("plan")
    require(isinstance(plan, dict), "supply a plan in record.json")
    intents = _intents(record)
    require(
        "feedback" not in plan, "use route with a Desk event, outside the frozen plan"
    )
    nodes = {}
    gaps = defaultdict(list)

    def add(ref, label, content, upstream=()):
        require(ref not in nodes, "duplicate plan reference")
        require(isinstance(label, str), "each map label must be text")
        nodes[ref] = {
            "label": label,
            "content": content,
            "depends_on": list(dict.fromkeys(upstream)),
        }

    question = _string(plan.get("question"), "research question")
    style = record.get("style", "")
    require(
        isinstance(style, str)
        and len(style.splitlines()) <= 1
        and not any(c in style for c in "\r\n"),
        "keep style guidance on one line",
    )
    require(isinstance(plan.get("audience", ""), str), "reader must be text")
    if plan.get("question_source"):
        decision = record.get("evidence", {}).get(
            identifier(plan["question_source"]), {}
        )
        require(
            decision.get("snapshot", {}).get("kind") == "decision",
            "The research question still depends on this decision. Change its source first.",
        )
    add(
        "question",
        question,
        {
            "question": question,
            "audience": plan.get("audience", ""),
            **({"thesis": plan["thesis"]} if plan.get("thesis") else {}),
        },
        ["source:" + identifier(plan["question_source"])]
        if plan.get("question_source")
        else (),
    )
    if not str(plan.get("audience") or "").strip():
        gaps["question"].append("Identify the reader.")
    sections, paragraphs, places = _section_data(record, plan)
    names = plan.get("claim_sources", {})
    require(
        isinstance(names, dict) and names.keys() <= record.get("claims", {}).keys(),
        "unknown claim in claim_sources",
    )
    for group, kind in KINDS.items():
        for name, obj in record.get(group, {}).items():
            ref = kind + ":" + identifier(name)
            deps = []
            body = dict(obj)
            require(
                not {"observed", "file_sha256", "source_project_id"}.intersection(body),
                "source observations are derived from the packet",
            )
            label = (
                obj.get("label") or obj.get("statement") or obj.get("source_id") or name
            )
            if group in ("evidence", "exhibits"):
                if group == "evidence" and obj.get("snapshot") is not None:
                    deps = core_snapshot.links(record, obj)
                    body["source_project_id"] = plan["source_project_id"]
                path = obj.get("path", "basis.md" if group == "evidence" else None)
                if path is not None:
                    require(
                        isinstance(path, str)
                        and path
                        and not path.startswith("/")
                        and all(p not in ("", ".", "..") for p in path.split("/"))
                        and "\\" not in path
                        and ":" not in path,
                        "unsafe linked packet path",
                    )
                    require(
                        path
                        not in (
                            "record.json",
                            record.get("manuscript"),
                            "main.md",
                            "main.tex",
                        ),
                        "expected a separate linked file",
                    )
                    body["file_sha256"] = files.get(path)
                    if not body["file_sha256"]:
                        gaps[ref].append("Linked file is missing.")
                if (
                    not isinstance(obj.get("locator"), str)
                    or not obj["locator"].strip()
                ):
                    gaps[ref].append("Identify the source location.")
                if group == "evidence" and not all(
                    isinstance(obj.get(k), str) and obj[k].strip()
                    for k in ("scope", "source_id")
                ):
                    gaps[ref].append("Identify the source and its scope.")
                if group == "evidence" and not path:
                    gaps[ref].append("Supply a local source snapshot.")
                if group == "evidence" and obj.get("local_note"):
                    require(
                        not obj.get("snapshot")
                        and not obj.get("origin")
                        and body.get("file_sha256") == obj.get("captured_sha256"),
                        "Check the local observation against its captured bytes.",
                    )
                if group == "exhibits" and obj.get("kind") not in ("figure", "table"):
                    gaps[ref].append("Identify the exhibit as a figure or table.")
                if group == "exhibits":
                    require(
                        type(obj.get("protected", False)) is bool,
                        "protected must be true or false",
                    )
                    if not obj.get("label"):
                        gaps[ref].append("Supply an exhibit label.")
                if obj.get("protected") and not path:
                    gaps[ref].append(
                        "Supply the approved exhibit file before freezing."
                    )
            elif group == "claims":
                deps = [
                    "question",
                    *("source:" + identifier(e) for e in _ids(names, name)),
                ]
                if len(deps) == 1:
                    gaps[ref].append("Select a source or keep the claim open.")
                if "relations" in obj:
                    roles = obj["relations"]
                    require(
                        isinstance(roles, dict)
                        and roles.keys() <= set(_ids(names, name))
                        and all(
                            v in ("support", "context", "qualifier", "counterevidence")
                            for v in roles.values()
                        ),
                        "Check the roles assigned to this claim's sources.",
                    )
                    if len(deps) > 1 and "support" not in roles.values():
                        gaps[ref].append(
                            "No source is marked as support. Check the intended strength of the claim."
                        )
                # A researcher can constrain an interpretation without providing
                # evidence for it. Keep these dependencies outside claim_sources.
                directions = obj.get("directions", {})
                require(isinstance(directions, dict), "Invalid decision links.")
                for key, scope in directions.items():
                    source = record["evidence"].get(identifier(key), {})
                    spec = source.get("snapshot", {})
                    require(
                        source.get("local_note")
                        or spec.get("kind") in ("journal", "decision"),
                        "Choose a saved decision, researcher entry or local note.",
                    )
                    require(
                        key not in names.get(name, []),
                        "Keep a decision separate from the evidence for this claim.",
                    )
                    _string(scope, "scope of the decision")
                    deps.append("source:" + key)
                if (
                    not isinstance(obj.get("statement"), str)
                    or not obj["statement"].strip()
                ):
                    gaps[ref].append("State the proposed claim.")
                if (
                    not isinstance(obj.get("warrant"), str)
                    or not obj["warrant"].strip()
                ):
                    gaps[ref].append(
                        "Explain why the selected evidence supports the claim."
                    )
                if obj.get("condition") is not None:
                    _string(obj["condition"], "claim condition")
            elif group == "terms" and not obj.get("label"):
                gaps[ref].append("Choose the term for this concept.")
            elif group == "examples" and not obj.get("parameters"):
                gaps[ref].append("Identify the example parameters.")
            add(ref, label, body, deps)

    anchors = _ids(plan, "spine_claim_ids")
    require(
        not anchors or plan.get("spine"), "Choose a narrative for these claims first."
    )
    require(
        set(anchors) <= record.get("claims", {}).keys(),
        "Remove this claim from the narrative before removing it from the plan.",
    )
    if plan.get("spine"):
        add(
            "spine",
            _string(plan["spine"], "narrative"),
            {"spine": plan["spine"]},
            ["question", *("claim:" + identifier(key) for key in anchors)],
        )
    for sid, item in sections.items():
        # Sibling paragraphs are context. A local change to one of them
        # does not invalidate the purpose of every other paragraph.
        section = "section:" + sid
        add(
            section,
            item.get("title", sid),
            {k: v for k, v in item.items() if k != "paragraphs"},
            ["question"] + (["spine"] if "spine" in nodes else []),
        )
        if not item.get("purpose"):
            gaps[section].append("Describe the section's role.")
    groups = defaultdict(list)
    live = set()
    for item in intents.values():
        if item.get("status") != "retired":
            require(item["intent_id"] not in live, "duplicate live intent in plan")
            live.add(item["intent_id"])
            pid = item.get("paragraph_id", record.get("paragraph_id"))
            require(pid in paragraphs, "assign a paragraph to each intent")
            groups[pid].append(item)
    earlier = set()
    for pid in [*places, *(p for p in paragraphs if p not in places)]:
        ref = "paragraph:" + identifier(pid)
        p = paragraphs[pid]
        upstream = [f"claim:{identifier(c)}" for c in _ids(p, "claim_ids")]
        for other in _ids(p, "requires_paragraphs"):
            if pid in places and other not in earlier:
                gaps[ref].append(
                    f"Introduce {other} earlier or revise this dependency."
                )
            upstream.append("paragraph:" + other)
        if pid in places:
            earlier.add(pid)
            sid = places[pid]
            upstream.append("section:" + sid)
        else:
            gaps[ref].append("Place this paragraph in the outline.")
        contract = {**p, "owner": p.get("owner", record.get("owner"))}
        if not all(
            isinstance(contract.get(k), str) and contract[k].strip()
            for k in ("owner", "purpose", "reader_question", "takeaway")
        ):
            gaps[ref].append(
                "Identify the owner, purpose, reader question and takeaway."
            )
        add(ref, p.get("purpose", pid), contract, upstream)
        for item in groups[pid]:
            node = _target(item)
            body = {
                **item,
                "approval": record.get("approvals", {}).get(item.get("decision_id")),
                "locks": [
                    lock
                    for lock in record.get("locked_spans", [])
                    if isinstance(lock, str)
                    or lock.get("intent_id", item["intent_id"]) == item["intent_id"]
                ],
            }
            up = [ref]
            require(
                not set(_ids(item, "claim_ids")) & set(_ids(item, "context_claim_ids")),
                "Choose either a reasoning link or a literal check for each claim.",
            )
            for key in _ids(item, "claim_ids"):
                claim = record.get("claims", {}).get(key, {})
                if not all(
                    isinstance(claim.get(k), str) and claim[k].strip()
                    for k in ("actor", "condition", "object")
                ):
                    gaps[node].append(
                        f"The literal check for {key} needs an actor, condition and object."
                    )
            for field, collection in _DEPENDENCIES.items():
                up.extend(
                    KINDS[collection] + ":" + identifier(x) for x in _ids(item, field)
                )
            for prior in _ids(item, "requires_intents"):
                ancestor = "intent:" + prior
                if pid in places and ancestor not in nodes:
                    gaps[node].append(
                        f"Introduce {prior} earlier or revise this dependency."
                    )
                up.append(ancestor)
            add(node, item.get("text", ""), body, up)
            if not item.get("text", "").strip():
                gaps[node].append("State what this sentence should do.")
            if item.get("status") not in (None, "approved", "proposed"):
                gaps[node].append(
                    "Resolve the intent's status before technical approval."
                )
            if (
                not p.get("claim_ids")
                and not item.get("claim_ids")
                and not item.get("context_claim_ids")
                and not item.get("non_claim_reason", "").strip()
            ):
                gaps[node].append(
                    "Link a claim or explain the non-claim role (e.g., a transition)."
                )
    for ref, node in nodes.items():
        require(
            all(u in nodes for u in node["depends_on"]), f"unknown dependency of {ref}"
        )
    try:
        TopologicalSorter({k: v["depends_on"] for k, v in nodes.items()}).prepare()
    except CycleError as exc:
        raise ValueError("Circular prerequisite in the argument") from exc

    # Make placement part of local identity. Preserve other branches across
    # edits to a paragraph's own contract or a single sentence's meaning.
    for sequence in (
        [f"section:{s}" for s in sections],
        *(
            ["paragraph:" + p for p in item.get("paragraphs", [])]
            for item in sections.values()
        ),
        *([_target(i) for i in group] for group in groups.values()),
    ):
        for index, ref in enumerate(sequence):
            previous = sequence[index - 1] if index else None
            # Adjacency identifies a place, not a dependency on a particular
            # version. A true prerequisite remains versioned in depends_on.
            if not versioned_order and previous and previous.startswith("intent:"):
                previous = previous.rsplit("@", 1)[0]
            nodes[ref]["previous"] = previous
    for ref, node in nodes.items():
        node["gaps"] = gaps[ref]
        node["digest"] = sha(dump(node))
    if packet is not None:
        core_snapshot.describe(record, nodes, packet)
    return nodes


def _dependents(nodes, roots):
    # A draft outline can put an explanation after a reference to it.
    # Traverse explicit edges independently of the current reading order.
    uses = defaultdict(list)
    for ref, node in nodes.items():
        for dep in node["depends_on"]:
            uses[dep].append(ref)
    return _closure(uses, roots)


def _closure(edges, roots):
    result = set(roots)
    stack = list(result)
    while stack:
        for nxt in edges.get(stack.pop(), ()):
            if nxt not in result:
                stack.append(nxt)
                result.add(nxt)
    return result


def _intent_names(refs):
    return sorted(
        {ref[7:].rsplit("@", 1)[0] for ref in refs if ref.startswith("intent:")}
    )


def delta(before, prior_files, after, files, *, edited=(), versioned_order=False):
    old = (
        project(before, prior_files, versioned_order=versioned_order)
        if "plan" in before
        else {}
    )
    new = (
        project(after, files, versioned_order=versioned_order)
        if "plan" in after
        else {}
    )
    changed = {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
    edits = set(edited)
    direct = {
        key
        for key, node in {**old, **new}.items()
        if key.startswith("intent:") and node["content"]["intent_id"] in edits
    }
    affected = _dependents(old, changed | direct) | _dependents(new, changed | direct)

    def summary(node):
        return {
            k: node[k]
            for k in ("label", "content", "depends_on", "previous")
            if k in node
        }

    return {
        "changed": sorted(changed),
        "direct_text_edits": sorted(edits),
        "edits": [
            {
                "ref": k,
                "before": summary(old[k]) if k in old else None,
                "after": summary(new[k]) if k in new else None,
            }
            for k in sorted(changed)
        ],
        "downstream": sorted(affected - changed - direct),
        "impacted_intents": _intent_names(affected),
        "unaffected_intents": _intent_names(new.keys() - affected),
        "style_changed": before.get("style", "") != after.get("style", ""),
    }


def exhibit_changes(before, prior_files, after, files, *, context, packets=None):
    """Detect substitution or removal even if a link or protection flag vanished."""

    def anchor(record, hashes, key):
        item = record.get("exhibits", {}).get(key)
        if not item:
            return None
        return {
            "exhibit": item,
            "file_sha256": hashes.get(item.get("path")),
            "uses": sorted(
                {
                    i["intent_id"]
                    for i in record["intents"]
                    if key in i.get("exhibit_ids", []) and i.get("status") != "retired"
                }
            ),
        }

    changes = []
    for key, obj in before.get("exhibits", {}).items():
        if obj.get("protected") is not True:
            continue
        old = anchor(before, prior_files, key)
        new = anchor(after, files, key)
        placement = None
        if packets is not None and obj.get("kind") == "figure":
            from .exhibits import compare_use

            placement = compare_use(obj, packets[0], prior_files, packets[1], files)
        # Referencing an unchanged drawing from a new intent is ordinary
        # planning. Taking away an earlier use is a separate editorial choice.
        if (
            not new
            or placement
            or old["exhibit"] != new["exhibit"]
            or old["file_sha256"] != new["file_sha256"]
            or set(old["uses"]) - set(new["uses"])
        ):
            item = {"id": key, "before": old, "after": new}
            if placement:
                item["placement"] = placement
            changes.append(
                {**item, "confirmation": sha(dump({"base": context, "change": item}))}
            )
    return changes


def placement_effects(record, files, changes):
    """Reopen mapped uses, including later intents that rely on those uses."""
    affected = set()
    for entry in changes:
        if entry.get("placement"):
            affected.update(entry["before"]["uses"])
    if affected and record.get("plan"):
        nodes = project(record, files)
        targets = [
            ref
            for ref in nodes
            if ref.startswith("intent:") and ref[7:].rsplit("@", 1)[0] in affected
        ]
        affected.update(_intent_names(_dependents(nodes, targets)))
    return affected


def _bundle(nodes, ref):
    refs = _closure({k: v["depends_on"] for k, v in nodes.items()}, [ref])
    return {k: v for k, v in nodes.items() if k in refs}
