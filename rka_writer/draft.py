"""Assemble individually supplied, researcher-selected sentences for local review.

This path is for a paper without prose. Existing text uses Writer/Suite's
byte-bounded revision workflow. Nothing here edits either kind of packet.
"""

from __future__ import annotations

from datetime import UTC, datetime

from . import graph, plan
from .checks import _literal, _string, check_document
from .io_utils import dump, identifier, read_json, require, sha


def _prior(nodes, ref):
    return {
        k: nodes[k].get("wording", {}).get("version_id")
        if nodes[k].get("wording", {}).get("current")
        else None
        for k in nodes[ref]["depends_on"]
        if k.startswith("intent:")
    }


def annotate(s, nodes):
    """Keep earlier wording visible even when its basis needs review."""
    latest = {}
    rounds = {r["context"]["round_id"]: r["context"] for r in s.state["rounds"]}
    for item in s.state.get("wording_decisions", []):
        plan.check_receipt(s, "wording", item)
        require(
            rounds.get(item["context"]["round_id"]) == item["context"],
            "wording belongs to a different snapshot",
        )
        latest[item["ref"]] = item
    for ref, node in nodes.items():
        item = latest.get(ref)
        if not item:
            continue
        current = bool(
            node["decision"]
            and item["technical_id"] == node["decision"]
            and not node["review"]
            and item["prerequisites"] == _prior(nodes, ref)
        )
        node["wording"] = {
            "decision_id": item["id"],
            "version_id": item["version_id"],
            "text": item["text"],
            "sha256": sha(item["text"].encode()),
            "current": current,
            "reason": item["reason"],
            "actor": item["actor"],
        }


def compare_selections(s, nodes, since):
    """Compare wording by intent ID, keeping changes separate from holds."""
    prior = {}
    order = [r["context"]["round_id"] for r in s.state["rounds"]]
    stop = order.index(since)
    eligible = set(order[: stop + 1])
    for item in s.state.get("wording_decisions", []):
        if item["context"]["round_id"] in eligible:
            prior[item["ref"]] = item["text"]
    selected = {
        key: node["wording"]["text"]
        for key, node in nodes.items()
        if node.get("wording")
    }
    return {
        "edits": [
            {"ref": ref, "before": prior.get(ref), "after": selected.get(ref)}
            for ref in dict.fromkeys([*prior, *selected])
            if prior.get(ref) != selected.get(ref)
        ],
        "identical": [k for k, v in selected.items() if v == prior.get(k)],
        "under_review": [k for k in selected if not nodes[k]["wording"]["current"]],
    }


def _line(ref, node, text):
    annotation = node["content"].get("annotation", node["label"])
    require(
        isinstance(annotation, str)
        and len(annotation.splitlines()) == 1
        and annotation == annotation.strip()
        and "-->" not in annotation
        and "<!--" not in annotation,
        "supply a single plain intent annotation",
    )
    return f"<!-- writer-intent: {ref[7:]} | {annotation} -->\n{text}\n"


def _validate(source, record, refs, *, previous=None):
    # Validate the selected unit. Paper-wide spans are checked on assembly.
    subset = {
        **record,
        "intents": [i for i in record["intents"] if graph._target(i) in refs],
        "locked_spans": [
            lock
            for lock in record.get("locked_spans", [])
            if isinstance(lock, dict)
            and lock.get("intent_id") in graph._intent_names(refs)
        ],
    }
    result = check_document(source, subset, filename="main.md", baseline=previous)
    require(
        len(result["sentences"]) == len(refs) and not result["issues"],
        "sentence check failed: " + str(result["issues"][:3]),
    )
    return result.get("review_prompts", [])


def _reading_preview(nodes, ref, text):
    """Place the sentence among its neighbors. Advice has no approval authority."""
    selected = nodes[ref]
    parent = next(k for k in selected["depends_on"] if k.startswith("paragraph:"))
    context = []
    notices = []
    earlier = []
    for key, node in nodes.items():
        if not key.startswith("intent:"):
            continue
        chosen = node.get("wording", {})
        known = chosen.get("text") if chosen.get("current") else None
        if key == ref:
            for term in selected["content"].get("term_lock_ids", []):
                obj = nodes["term:" + term]["content"]
                definition = obj.get("definition")
                if definition and not any(
                    _literal(line, definition) for line in [*earlier, text]
                ):
                    notices.append(
                        f"Can the reader recover the meaning of {obj['label']} here? The expected explanation was not located."
                    )
            for claim in (
                nodes[parent]["content"].get("claim_ids", [])
                + selected["content"].get("claim_ids", [])
                + selected["content"].get("context_claim_ids", [])
            ):
                condition = nodes["claim:" + claim]["content"].get("condition")
                if (
                    condition
                    and context
                    and context[-1]["text"]
                    and all(
                        _literal(line.casefold(), condition.casefold())
                        for line in (context[-1]["text"], text)
                    )
                ):
                    notices.append(
                        f"The preceding sentence also states “{condition}”. Is the second qualification useful to this reader?"
                    )
            known = text
        if parent in node["depends_on"]:
            context.append(
                {
                    "ref": key,
                    "text": known,
                    "purpose": node["label"],
                    "target": key == ref,
                }
            )
        if known:
            earlier.append(known)
    return {
        "sentences": context,
        "reader_question": nodes[parent]["content"]["reader_question"],
        "takeaway": nodes[parent]["content"]["takeaway"],
        "advisory": list(dict.fromkeys(notices)),
    }


def proposal(s, name, text):
    """Review the original, replacement, local meaning and knock-on effects."""
    require(s.meta["manuscript"] is None, "use an admitted revision for existing text")
    require(
        isinstance(text, str)
        and text
        and text.strip() == text
        and len(text.splitlines()) == 1,
        "supply one sentence on one line",
    )
    view = plan.overview(s)
    nodes = view["nodes"]
    ref = "intent:" + name
    require(ref in nodes, "choose a current intent@version")
    node = nodes[ref]
    require(
        node["decision"] and not node["review"], "review this technical scope first"
    )
    prior = _prior(nodes, ref)
    require(all(prior.values()), "select the prerequisite wording first")
    record = read_json(s.root / "packet/record.json")
    require(not record.get("remaps"), "use the annotated base for a remap")
    source = _line(ref, node, text)
    old = node.get("wording")
    if old and old["current"] and text != old["text"]:
        for span in record.get("locked_spans", []):
            phrase = span if isinstance(span, str) else span["text"]
            if phrase in old["text"] and (
                isinstance(span, str)
                or span.get("intent_id", node["content"]["intent_id"])
                == node["content"]["intent_id"]
            ):
                require(
                    text.count(phrase) == old["text"].count(phrase),
                    "protected passage changed",
                )
    prior_source = _line(ref, node, old["text"]) if old and old["current"] else None
    prompts = _validate(source, record, {ref}, previous=prior_source)
    reading = _reading_preview(nodes, ref, text)
    reading["advisory"].extend(p["message"] for p in prompts)
    downstream = (
        sorted(
            k
            for k in graph._dependents(nodes, [ref]) - {ref}
            if k.startswith("intent:") and nodes[k].get("wording", {}).get("current")
        )
        if not old or not old["current"] or old["text"] != text
        else []
    )
    result = {
        "context": view["context"],
        "ref": ref,
        "technical_id": node["decision"],
        "before": old,
        "text": text,
        "reading_preview": reading,
        "basis": {k: v["content"] for k, v in graph._bundle(nodes, ref).items()},
        "prerequisites": prior,
        "review_after_change": downstream,
        "feedback": [r for r in view["feedback"] if ref in r["affected"]],
        "authority": "Local candidate only. Check meaning, audience and evidence before selection.",
    }
    s.current()
    return {**result, "scope_sha256": sha(dump(result))}


def select(s, name, text, *, decision_id, actor, reason, expected, meaning_checked):
    require(meaning_checked is True, "record the author's meaning check")
    ref = "intent:" + name
    item = {
        "context": dict(s.context),
        "id": identifier(decision_id),
        "ref": ref,
        "text": text,
        "actor": _string(actor, "author"),
        "reason": _string(reason, "reason"),
        "scope_sha256": expected,
    }
    for old in s.state.get("wording_decisions", []):
        if old["id"] == decision_id:
            s.current()
            plan.check_receipt(s, "wording", old)
            require(
                all(old[k] == v for k, v in item.items()),
                "wording decision ID collision",
            )
            return old
    view = proposal(s, name, text)
    require(expected == view["scope_sha256"], "wording scope changed. Review again.")
    old = view["before"]
    item.update(
        version_id=old["version_id"]
        if old and old["current"] and old["text"] == text
        else decision_id,
        technical_id=view["technical_id"],
        prerequisites=view["prerequisites"],
        meaning_checked=True,
        recorded_at=datetime.now(UTC).isoformat(),
    )
    return plan.store_receipt(s, "wording", item)


def assemble(s, *, section=None):
    """Return a checked passage in outline order. Never fill an unapproved gap."""
    require(s.meta["manuscript"] is None, "use the existing manuscript workflow")
    view = plan.overview(s)
    paragraphs, missing, selected = {}, [], {}
    scope = "section:" + section if section else None
    require(scope is None or scope in view["nodes"], "unknown section")
    sections = {
        k for k in view["nodes"] if k.startswith("section:") and scope in (None, k)
    }
    for ref, node in view["nodes"].items():
        if ref.startswith("paragraph:"):
            parent = next(
                (k for k in node["depends_on"] if k.startswith("section:")), None
            )
            if not parent or (scope and parent != scope):
                continue
            sections.discard(parent)
            paragraphs[ref] = []
        if not ref.startswith("intent:"):
            continue
        pid = next(k for k in node["depends_on"] if k.startswith("paragraph:"))
        if pid not in paragraphs:
            continue
        wording = node.get("wording", {})
        if not wording.get("current"):
            missing.append(ref)
            continue
        paragraphs[pid].append(_line(ref, node, wording["text"]))
        selected[ref] = wording["decision_id"]
    missing.extend(k for k, v in paragraphs.items() if not v)
    missing.extend(sorted(sections))
    require(
        selected and not missing,
        "unresolved selection: " + ", ".join(missing or ["empty outline"]),
    )
    source = "\n".join("".join(lines) for lines in paragraphs.values())
    record = read_json(s.root / "packet/record.json")
    live = [i for i in record["intents"] if graph._target(i) in selected]
    local_spans = [
        v
        for v in record.get("locked_spans", [])
        if isinstance(v, dict) and v.get("intent_id") in graph._intent_names(selected)
    ]
    if scope:
        require(
            all(
                isinstance(v, dict) and v.get("intent_id")
                for v in record.get("locked_spans", [])
            ),
            "paper-wide locks need full assembly",
        )
        record = {**record, "locked_spans": local_spans}
    result = check_document(source, {**record, "intents": live}, filename="main.md")
    require(
        not result["issues"] and len(result["sentences"]) == len(selected),
        "review the assembled passage: " + str(result["issues"][:3]),
    )
    s.current()
    return {
        "context": view["context"],
        "status": "local_candidate",
        "section": section,
        "outside_outline": [
            ref
            for ref, node in view["nodes"].items()
            if ref.startswith("paragraph:")
            and not any(k.startswith("section:") for k in node["depends_on"])
        ],
        "selections": selected,
        "source_sha256": sha(source.encode()),
        "source": source,
    }
