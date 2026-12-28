"""Derive a private, disposable revision inventory from a checked V0 passage."""

from __future__ import annotations

import re
from html import escape
from itertools import groupby

from . import workflow
from .checks import _DEPENDENCIES, _literal
from .io_utils import inside, read_json, require

_QUESTIONS = {
    "definition_not_located": "Where does the reader learn what this term means? The expected phrase was absent.",
    "definition_after_first_use": "Can a reader understand the first use before reaching this definition?",
    "unlinked_forbidden_form": "Does this apparent alias refer to the same concept?",
    "unlinked_term": "Is this another use of the concept or a different sense of the word?",
    "setup_not_yet_located": "Can the reader recover the assumptions before this example is reused?",
    "missing_exhibit": "Where is the referenced figure or table?",
    "missing_evidence": "Where is the source for this use?",
}


def _ref(item):
    return f"{item['intent_id']}@{item['version']}"


def _history(session):
    """Index ledger events, without treating a preview or acceptance as delivery."""
    for event in session.events:
        data = event["payload"]
        kind = event["kind"]
        entry = {k: event[k] for k in ("round_id", "id", "kind", "parents")}
        if kind == "request":
            entry.update({k: data[k] for k in ("request_id", "event", "category")})
            route = session.state.get("feedback_routes", {}).get(event["id"])
            if route:
                entry.update(layer=route["layer"], targets=route["targets"])
        elif kind == "admission":
            entry["intents"] = [_ref(b["intent"]) for b in data["bindings"]]
            entry["remaps"] = data["remaps"]
        elif kind == "preview":
            entry["candidate_manifest_sha256"] = data["candidate_manifest"]["sha256"]
        elif kind == "review":
            entry["verdict"] = data["verdict"]
            entry["candidate_manifest_sha256"] = data["candidate_sha256"]
        elif kind == "disposition":
            entry.update(
                {
                    k: data[k]
                    for k in ("request_ids", "outcome", "decision_id", "reason")
                }
            )
        elif kind == "delivery":
            entry.update({k: data[k] for k in ("delivery_id", "action", "state")})
        yield entry


def _location(row):
    return {
        "intent": _ref(row),
        "line": row["line"],
        "paragraph_id": row["paragraph_id"],
    }


def _outline(record, sentences, items, changed):
    sections = {
        pid: section
        for section in record.get("plan", {}).get("outline", [])
        for pid in section.get("paragraphs", [])
    }
    for pid, rows in groupby(sentences, key=lambda row: row["paragraph_id"]):
        paragraph = record.get("paragraphs", {}).get(pid) or record
        entries = []
        for row in rows:
            item = items[workflow.key(row)]
            entries.append(
                {
                    **_location(row),
                    "visible": row["visible"],
                    "purpose": item["text"],
                    "decision_id": item.get("decision_id"),
                    "locked": bool(item.get("locked_text")),
                    "locked_fragments": [
                        text
                        for lock in record.get("locked_spans", [])
                        if (
                            not isinstance(lock, dict)
                            or lock.get("intent_id", row["intent_id"])
                            == row["intent_id"]
                        )
                        and (text := lock if isinstance(lock, str) else lock["text"])
                        in row["text"]
                    ],
                    "changed_from_base": row["intent_id"] in changed,
                    "links": {k: item[k] for k in _DEPENDENCIES if item.get(k)},
                    "quantities": item.get("quantities", []),
                }
            )
        yield {
            "paragraph_id": pid,
            "section": sections.get(pid, {}).get("title"),
            "reader_question": paragraph.get("reader_question"),
            "takeaway": paragraph.get("takeaway"),
            "purpose": paragraph["purpose"],
            "owner": paragraph.get("owner", record.get("owner")),
            "sentences": entries,
        }


def _dependencies(report, record, rows, items, packet, files):
    """Use explicit links. A match outside a lock is a question for the author."""
    linked = {name: {} for name in _DEPENDENCIES.values()}
    for row in rows:
        item = items[workflow.key(row)]
        for field, collection in _DEPENDENCIES.items():
            for name in item.get(field, []):
                entry = linked[collection].setdefault(name, {"uses": []})
                entry["uses"].append(dict(_location(row), via=field))

    def review(code, name, use):
        report["review_items"].append(
            {
                "code": code,
                "id": name,
                "intent": use["intent"],
                "line": use["line"],
                "message": _QUESTIONS[code],
            }
        )

    for collection, references in linked.items():
        for name, entry in references.items():
            obj = record[collection][name]
            first = entry["uses"][0]
            if collection == "terms":
                entry.update(label=obj["label"], variants=obj.get("variants", []))
                phrase = obj.get("definition")
                if phrase is not None:
                    require(
                        isinstance(phrase, str) and phrase.strip(),
                        "empty term definition",
                    )
                    entry["definition"] = phrase
                    matches = [
                        _location(r) for r in rows if _literal(r["visible"], phrase)
                    ]
                    entry["definition_locations"] = matches
                    if not matches:
                        review("definition_not_located", name, first)
                    elif matches[0]["line"] > first["line"]:
                        review("definition_after_first_use", name, first)
                allowed = [entry["label"], *entry["variants"]]
                for row in rows:
                    if name in items[workflow.key(row)].get("term_lock_ids", []):
                        continue
                    if any(
                        _literal(row["visible"], alias)
                        for alias in obj.get("forbidden", [])
                    ):
                        review("unlinked_forbidden_form", name, _location(row))
                    elif any(_literal(row["visible"], form) for form in allowed):
                        review("unlinked_term", name, _location(row))
            elif collection == "examples":
                entry["parameters"] = obj.get("parameters", {})
                if first["via"] == "reuse_example_ids":
                    review("setup_not_yet_located", name, first)
            elif collection == "claims":
                entry.update(
                    {
                        k: obj[k]
                        for k in ("statement", "actor", "condition", "object")
                        if k in obj
                    }
                )
                entry["quantities"] = obj.get("quantities", [])
            else:
                fields = (
                    ("kind", "label", "locator")
                    if collection == "exhibits"
                    else ("source_id", "scope", "locator")
                )
                entry.update({k: obj.get(k) for k in fields})
                if collection == "exhibits":
                    entry.update(
                        protected=obj.get("protected", False),
                        preserve=obj.get("preserve"),
                    )
                path = obj.get("path", "basis.md" if collection == "evidence" else None)
                entry["file_status"] = "outside_packet"
                if path is not None:
                    inside(packet, path)
                    require(
                        path not in (report["manuscript"], "record.json"),
                        "expected a separate packet file",
                    )
                    entry.update(path=path, sha256=files.get(path))
                    entry["file_status"] = "present" if path in files else "missing"
                    if path not in files:
                        review(
                            "missing_"
                            + ("exhibit" if collection == "exhibits" else "evidence"),
                            name,
                            first,
                        )
    return linked


def inventory(session, candidate=None, preview=None, suite=None, reading_round=None):
    """Build from a single checked snapshot, never a guessed or stale working copy."""
    require(not (candidate is not None and preview is not None), "select one target")
    session.current()
    name, _, record = workflow.inputs(session)
    if preview is not None:
        checked = workflow.inspect_candidate(
            session, preview, suite, reading_round=reading_round
        )
    else:
        checked = workflow.check(session, candidate, reading_round=reading_round)
    kind = (
        "preview"
        if preview is not None
        else "candidate"
        if candidate is not None
        else "base"
    )
    if kind == "base":
        record = workflow.base_record(record)
    report = {
        "context": dict(session.context),
        "manuscript": name,
        "target": kind,
        "source_sha256": checked["source_sha256"],
        "preview_id": preview,
        "candidate_manifest_sha256": checked.get("candidate_sha256"),
        "issues": checked["issues"],
        "raw_blocking": checked.get("raw_blocking"),
        "review_items": list(checked.get("review_prompts", [])),
        "paragraphs": [],
        "dependencies": {},
        "history": list(_history(session)),
        "open_debt": [d for d in session.state["debt"] if not d.get("cleared_in")],
        "remaps": record.get("remaps", []),
        "locked_spans": record.get("locked_spans", []),
    }
    if reading_round is not None:
        report["reading_comparison"] = checked["reading_comparison"]
    if not checked["issues"]:
        items = {workflow.key(i): i for i in record["intents"]}
        rows = checked["sentences"]
        report["paragraphs"] = list(
            _outline(record, rows, items, set(checked["impacted"]))
        )
        report["dependencies"] = _dependencies(
            report,
            record,
            rows,
            items,
            session.root / "packet",
            read_json(session.root / "manifest.json"),
        )
    session.current()
    return report


def _text(value):
    # All manuscript and metadata strings are data, including Markdown and HTML.
    clean = escape(" ".join(str(value).split()), quote=False)
    return re.sub(r"([\\`*_{}\[\]#|~])", r"\\\1", clean)


def markdown(doc):
    """Plain private handover. Never included in the blind reader edition."""
    ctx = doc["context"]
    lines = [
        "# Revision inventory",
        "",
        f"Private · {_text(ctx['paper_id'])} · {_text(ctx['round_id'])} · {_text(ctx['base_revision'])} · {doc['target']}",
        "",
        f"{_text(doc['manuscript'])} · `{doc['source_sha256']}`",
        "",
        "Only the selected passage and declared links are covered. Inspect meaning and artwork separately.",
    ]
    if doc["issues"]:
        lines += ["", "The passage failed structural checks. The outline is withheld."]
    if doc["raw_blocking"]:
        lines += ["", "The Suite reported blocking findings."]
    if doc["review_items"]:
        lines += ["", "## Questions for the editor", ""]
    for issue in doc["issues"] + doc["review_items"]:
        key = issue.get("intent") or issue.get("intent_id") or "passage"
        lines.append(
            f"- L{issue.get('line') or '?'} · {_text(key)} · {_text(issue.get('id', issue['code']))} · {_text(issue.get('message', ''))}"
        )
    for paragraph in doc["paragraphs"]:
        label = (
            (_text(paragraph["section"]) + " · ") if paragraph.get("section") else ""
        )
        lines += [
            "",
            f"## {label}{_text(paragraph['paragraph_id'])} · {_text(paragraph['purpose'])}",
            "",
            f"Owner · {_text(paragraph['owner'])}",
            "",
        ]
        for field, title in (
            ("reader_question", "Reader’s question"),
            ("takeaway", "Takeaway"),
        ):
            if paragraph.get(field):
                lines.extend([title + " · " + _text(paragraph[field]), ""])
        for row in paragraph["sentences"]:
            marks = (" · edited" if row["changed_from_base"] else "") + (
                " · locked" if row["locked"] else ""
            )
            lines.append(
                f"- L{row['line']} · **{_text(row['intent'])}**{marks} · {_text(row['purpose'])}"
            )
            lines.append(f"  - {_text(row['visible'])}")
            for lock in row["locked_fragments"]:
                lines.append("  - Preserve · " + _text(lock))
    for collection, refs in sorted(doc["dependencies"].items()):
        if not refs:
            continue
        lines += ["", "## " + collection.capitalize(), ""]
        for key, entry in sorted(
            refs.items(), key=lambda pair: (pair[1]["uses"][0]["line"], pair[0])
        ):
            label = entry.get(
                "label", entry.get("statement", entry.get("object", entry.get("scope")))
            )
            lines.append(
                f"- **{_text(key)}**" + (f" · {_text(label)}" if label else "")
            )
            if "definition" in entry:
                locs = ", ".join(
                    f"L{loc['line']}" for loc in entry["definition_locations"]
                )
                lines.append(
                    f"  - Definition · {_text(entry['definition'])} · {locs or 'not located'}"
                )
            if "locator" in entry:
                lines.append(
                    f"  - {_text(entry['locator'])} · {_text(entry['file_status'].replace('_', ' '))}"
                )
            if entry.get("protected"):
                lines.append(
                    "  - Protected exhibit · "
                    + _text(entry.get("preserve") or "Review changes separately.")
                )
            for param, value in sorted(entry.get("parameters", {}).items()):
                shown = " ".join(filter(None, (value["value"], value.get("unit", ""))))
                lines.append(
                    f"  - {_text(param)} · {_text(shown)} · {_text(value['locator'])}"
                )
            for use in entry["uses"]:
                role = {"example_ids": "setup", "reuse_example_ids": "reuse"}.get(
                    use["via"], "use"
                )
                lines.append(f"  - {role} · L{use['line']} · {_text(use['intent'])}")
    if "reading_comparison" in doc:
        comp = doc["reading_comparison"]
        lines += [
            "",
            "## Changes since the reading version",
            "",
            "Reference · " + _text(comp["reading"]["round_id"]),
        ]
        if comp["unavailable"]:
            lines.append(
                "Comparison unavailable. Check the diagnostic codes in the JSON report."
            )
        else:
            comparisons = [
                ("Current base", "base_to_target"),
                ("Reading version", "reading_to_target"),
            ]
            if comp["reading"]["round_id"] == comp["base"]["round_id"]:
                comparisons = [("Reading version (current base)", "reading_to_target")]
            for title, field in comparisons:
                lines += ["", f"### {title} to target", ""]
                for change in comp[field]:
                    for side in ("before", "after"):
                        for row in change[side]:
                            lines.append(
                                f"- {side} · {_text(row['intent_id'])}@{row['version']} · {_text(row['visible'])}"
                            )
                if not comp[field]:
                    lines.append("No visible sentence changes.")
        for f in comp["other_files_since_reading"]:
            lines.append("- Changed packet file · " + _text(f["path"]))
    lines += ["", "## History and outstanding work", ""]
    for event in doc["history"]:
        what = (
            event.get("outcome")
            or event.get("state")
            or event.get("event")
            or event.get("verdict")
            or ", ".join(event.get("intents", []))
        )
        lines.append(
            f"- {_text(event['round_id'])} · {_text(event['id'])} · {event['kind']}"
            + (f" · {_text(what)}" if what else "")
        )
        if "reason" in event:
            lines.append("  - " + _text(event["reason"]))
        if event.get("targets"):
            lines.append(
                "  - "
                + _text(event["layer"])
                + " · "
                + _text(", ".join(event["targets"]))
            )
    for debt in doc["open_debt"]:
        lines.append(
            f"- Open · {_text(', '.join(debt['intents']))} · {_text(debt['reason'])}"
        )
    if not doc["history"] and not doc["open_debt"]:
        lines.append("No decisions, admissions, deliveries or open debt recorded.")
    return "\n".join(lines) + "\n"
