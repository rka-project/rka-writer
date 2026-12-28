"""Small, typed edits to proposed plans. Never accept paths or entire records from the UI."""

from __future__ import annotations

import re
from copy import deepcopy

from ..checks import _ids
from ..core_snapshot import observe
from ..graph import _target, project
from ..io_utils import dump, identifier, inside, require, sha
from .core import parse, signal

FIELDS = {
    "question": ("question", "audience", "thesis"),
    "spine": ("spine",),
    "claim": ("statement", "condition", "warrant", "uncertainty"),
    "section": ("title", "purpose"),
    "paragraph": ("purpose", "reader_question", "takeaway", "entry", "exit", "owner"),
    "intent": ("text", "non_claim_reason"),
    "term": ("label", "definition"),
    "source": ("label", "locator", "scope", "role", "use_limit"),
}
MULTIPLE = {
    "spine": ("spine_claim_ids",),
    "claim": ("sources",),
    "paragraph": ("claim_ids", "requires_paragraphs"),
    "intent": (
        "context_claim_ids",
        "term_lock_ids",
        "evidence_use_ids",
        "requires_intents",
    ),
    "term": ("variants",),
}
ROLES = ("support", "qualifier", "counterevidence", "context")
SINGULAR = {
    "claim": "claims",
    "paragraph": "paragraphs",
    "term": "terms",
    "source": "evidence",
}
PRIMARY = {
    "question": "question",
    "spine": "spine",
    "claim": "statement",
    "paragraph": "purpose",
    "source": "label",
    "section": "title",
    "intent": "text",
    "term": "label",
}


def text(value, *, required=False, limit=4000):
    require(
        isinstance(value, str) and len(value) <= limit and "\0" not in value,
        f"Use plain text up to {limit} characters.",
    )
    value = value.strip()
    require(value or not required, "Enter a value first.")
    return value


def strict(data, fields):
    require(
        isinstance(data, dict) and not (data.keys() - set(fields)),
        "Unexpected fields. Reload the form.",
    )


def key_for(record, kind):
    index = 1
    while True:
        key = f"{kind}-{index}"
        if kind == "intent":
            free = not any(i["intent_id"] == key for i in record["intents"])
        elif kind == "section":
            free = not any(i["id"] == key for i in record["plan"]["outline"])
        else:
            free = key not in record[SINGULAR[kind]]
        if free:
            return key
        index += 1


def locate(record, ref):
    kind, _, name = ref.partition(":")
    require(kind in FIELDS, "This item is read-only.")
    if ref in ("question", "spine"):
        return kind, ref, record["plan"]
    identifier(name)
    if kind in SINGULAR:
        obj = record[SINGULAR[kind]].get(name)
    elif kind == "intent":
        obj = next(
            (
                i
                for i in record["intents"]
                if _target(i) == ref and i.get("status") != "retired"
            ),
            None,
        )
    elif kind == "section":
        obj = next((i for i in record["plan"]["outline"] if i["id"] == name), None)
    else:
        obj = None
    require(obj is not None, "That item is no longer in this plan.")
    return kind, name, obj


def section_for(record, key):
    return next(
        (sec for sec in record["plan"]["outline"] if key in sec["paragraphs"]), None
    )


def _insert(record, kind, parent, seed):
    require(
        kind in ("claim", "section", "paragraph", "intent", "term"),
        "Unknown plan item.",
    )
    name = kind + "-" + seed if seed else key_for(record, kind)
    obj = {}
    if kind == "section":
        obj.update(id=name, paragraphs=[])
        record["plan"]["outline"].append(obj)
    elif kind == "intent":
        pid = identifier(parent)
        require(pid in record["paragraphs"], "Choose a paragraph first.")
        obj.update(intent_id=name, version=1, paragraph_id=pid)
        record["intents"].append(obj)
        return _target(obj)
    else:
        record[SINGULAR[kind]][name] = obj
        if kind == "paragraph" and parent:
            locate(record, "section:" + parent)[2]["paragraphs"].append(name)
    return kind + ":" + name


def _set(record, ref, values, creating):
    kind, key, obj = locate(record, ref)
    lists = MULTIPLE.get(kind, ())
    extra = ["relations", "directions"] if kind == "claim" else []
    if kind == "question":
        extra.append("question_source")
    strict(values, [*FIELDS[kind], *lists, *extra])
    require(values, "No changes to preview.")
    original = deepcopy(obj)
    if kind == "question" and "question_source" in values:
        anchor = values["question_source"]
        if anchor is None:
            obj.pop("question_source", None)
        else:
            item = record["evidence"].get(identifier(anchor), {})
            require(
                item.get("snapshot", {}).get("kind") == "decision",
                "Select a saved Core decision as the basis of the question.",
            )
            obj["question_source"] = anchor
    for field in FIELDS[kind]:
        if field not in values:
            continue
        value = text(values[field])
        if field == "role":
            require(value in ROLES, "Choose a source role.")
        if field == "use_limit":
            require(
                obj.get("snapshot", {}).get("kind") == "claim",
                "Only a Core claim has this use limit.",
            )
            obj["snapshot"][field] = value
        elif value or field in obj:
            if field == "condition" and not value:
                obj.pop(field, None)
            else:
                obj[field] = value
    require(
        obj.get(PRIMARY[kind], "").strip(),
        f"Enter the {PRIMARY[kind].replace('_', ' ')}.",
    )
    for field in lists:
        if field not in values:
            continue
        ids = _ids(values, field)
        if field == "sources":
            record["plan"]["claim_sources"][key] = ids
        elif ids or field in obj:
            obj[field] = ids
    if kind == "claim" and "directions" in values:
        requested = values["directions"]
        require(isinstance(requested, dict), "Choose the applicable decisions.")
        if requested:
            obj["directions"] = {
                identifier(k): text(v, required=True) for k, v in requested.items()
            }
        else:
            obj.pop("directions", None)
    if kind == "claim" and (creating or "relations" in values or "sources" in values):
        before = original.get("relations", {})
        selected = record["plan"]["claim_sources"].setdefault(key, [])
        new = values.get("relations", {})
        strict(new, selected)
        roles = {}
        for source in selected:
            require(source in record["evidence"], "Unknown source.")
            role = new.get(
                source,
                before.get(source, record["evidence"][source].get("role", "context")),
            )
            if role not in ROLES and source not in new:
                role = "context"
            require(role in ROLES, "Unknown evidence relation.")
            roles[source] = role
        if new or before or creating:
            obj["relations"] = roles
    if kind == "intent" and not creating and original != obj:
        require(
            not obj.get("locked_text") and not obj.get("decision_id"),
            "Use the revision workflow for an approved intent.",
        )
        obj["version"] += 1
        for other in record["intents"]:
            if "requires_intents" in other:
                other["requires_intents"] = [
                    _target(obj)[7:] if t == key else t
                    for t in other["requires_intents"]
                ]
        return _target(obj)
    return ref


def move(record, ref, cmd):
    kind, name, obj = locate(record, ref)
    direction = cmd.get("direction")
    if kind == "paragraph" and "section" in cmd:
        old = section_for(record, name)
        if old:
            old["paragraphs"].remove(name)
        if cmd["section"] is not None:
            target = locate(record, "section:" + identifier(cmd["section"]))[2]
            target["paragraphs"].append(name)
        return
    require(direction in ("up", "down"), "Choose a direction.")
    if kind == "section":
        items = record["plan"]["outline"]
        indices = list(range(len(items)))
        i = items.index(obj)
    elif kind == "paragraph":
        section = section_for(record, name)
        require(section, "Place this paragraph first.")
        items = section["paragraphs"]
        indices = list(range(len(items)))
        i = items.index(name)
    else:
        require(kind == "intent", "Only outline items can move.")
        items = record["intents"]
        indices = [
            n
            for n, it in enumerate(items)
            if it["paragraph_id"] == obj["paragraph_id"]
            and it.get("status") != "retired"
        ]
        i = indices.index(items.index(obj))
    j = i + (1 if direction == "down" else -1)
    require(0 <= j < len(indices), "Already at the edge of this group.")
    a, b = indices[i], indices[j]
    items[a], items[b] = items[b], items[a]


def _outline(record, raw, seed):
    """Append a reviewed outline as one local revision, leaving existing links intact."""
    text(raw, required=True, limit=64000)
    parent = paragraph = focus = None
    count = 0
    for lineno, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        count += 1
        require(count <= 300, "Paste up to 300 outline items at once.")
        message = f"Line {lineno}. "
        heading = re.fullmatch(r"#{1,6}\s+(.+)", line)
        bullet = re.fullmatch(r"([ \t]*)[-*]\s+(.+)", line)
        if heading:
            kind, value, dest = "section", heading[1], None
            keys = ("title", "purpose")
        elif bullet and not bullet[1]:
            require(parent, message + "Introduce a section with # first.")
            kind, value, dest = "paragraph", bullet[2], parent
            keys = ("purpose", "reader_question", "takeaway")
        elif bullet:
            require(paragraph, message + "Introduce a paragraph before an intent.")
            kind, value, dest = "intent", bullet[2], paragraph
            keys = ("text",)
        else:
            raise ValueError(
                message + "Use a # heading, a - paragraph or an indented - intent."
            )
        parts = [part.strip() for part in value.split("|")]
        require(parts[0], message + "Add the item text.")
        require(len(parts) <= len(keys), message + "Too many fields for this item.")
        token = f"{seed}-{count}" if seed else None
        ref = _insert(record, kind, dest, token)
        _set(record, ref, dict(zip(keys, parts, strict=False)), True)
        if kind == "section":
            focus = focus or ref
            parent = ref.split(":", 1)[1]
            paragraph = None
        elif kind == "paragraph":
            paragraph = ref.split(":", 1)[1]
    require(focus, "Start with a # section heading.")
    return focus


def edit(before, cmd, *, seed=None):
    record = deepcopy(before)
    op = cmd.get("op")
    ref = cmd.get("ref")
    if op in ("add", "edit"):
        if op == "add":
            strict(cmd, ["op", "kind", "parent", "values"])
            ref = _insert(record, cmd["kind"], cmd.get("parent"), seed)
        else:
            strict(cmd, ["op", "ref", "values"])
        ref = _set(record, ref, cmd["values"], op == "add")
    elif op == "outline":
        strict(cmd, ["op", "text"])
        ref = _outline(record, cmd["text"], seed)
    elif op == "move":
        strict(cmd, ["op", "ref", "section", "direction"])
        move(record, ref, cmd)
    elif op == "remove":
        strict(cmd, ["op", "ref"])
        kind, key, obj = locate(record, ref)
        if kind == "section":
            require(
                not obj["paragraphs"], "Move or park this section’s paragraphs first."
            )
            record["plan"]["outline"].remove(obj)
        elif kind == "paragraph":
            require(
                not any(i.get("paragraph_id") == key for i in record["intents"]),
                "Park this paragraph or remove its intents first.",
            )
            section = section_for(record, key)
            if section:
                section["paragraphs"].remove(key)
            record["paragraphs"].pop(key)
        elif kind == "intent":
            require(
                not obj.get("locked_text") and not obj.get("decision_id"),
                "An approved intent needs a remap.",
            )
            record["intents"].remove(obj)
        elif kind == "spine":
            record["plan"].pop("spine", None)
            record["plan"].pop("spine_claim_ids", None)
        elif kind in SINGULAR:
            record[SINGULAR[kind]].pop(key)
            if kind == "claim":
                record["plan"]["claim_sources"].pop(key, None)
        else:
            raise ValueError("Keep a central question.")
        ref = "question"
    else:
        raise ValueError("Unknown edit.")
    require(record != before, "Nothing changed.")
    return record, ref


def normalize(record):
    """Normalize only the empty collections used for adding provisional items."""
    require(
        "plan" in record
        and record.get("manuscript") is None
        and not record.get("core_bindings"),
        "Select an exploratory paper. Existing manuscripts stay in the revision workflow.",
    )
    for k in ("paragraphs", "evidence", "claims", "terms", "exhibits", "examples"):
        record.setdefault(k, {})
    record["plan"].setdefault("outline", [])
    record["plan"].setdefault("claim_sources", {})
    for section in record["plan"]["outline"]:
        section.setdefault("paragraphs", [])
    return record


def saved_ref(ref):
    return re.sub(r"@\d+$", "", ref) if ref.startswith("intent:") else ref


def validate(record, files, packet, *, incoming=None):
    require(
        len(dump(record)) <= 262144,
        "The plan exceeds 256 KiB. Shorten the notes or split the paper.",
    )
    nodes = project(record, files)
    for key, item in record["evidence"].items():
        if not item.get("snapshot"):
            continue
        require(
            item["captured_sha256"] == files.get(item["path"]),
            "Captured source changed.",
        )
        raw = (incoming or {}).get(item["path"])
        if raw is None:
            raw = inside(packet.parent / "research", item["path"]).read_bytes()
        require(sha(raw) == item["captured_sha256"], "The local snapshot changed.")
        data = parse(raw)
        _, gaps = observe(record, item, data)
        node = nodes["source:" + key]
        node["gaps"].extend(gaps)
        kind = item["snapshot"]["kind"]
        node["standing"] = {
            "kind": kind,
            "state": signal(kind, data),
            "attribution": data.get("decided_by")
            if kind == "decision"
            else data.get("source"),
            "successor": data.get("superseded_by"),
            "revision": item.get("revision"),
        }
    for key, item in record["evidence"].items():
        spec = item.get("snapshot", {})
        if spec.get("kind") == "claim":
            nodes["source:" + key]["standing"]["journal"] = nodes[
                "source:" + spec["journal"]
            ]["standing"]
    require(
        all(
            not n["content"].get("decision_id")
            for k, n in nodes.items()
            if k.startswith("intent:")
        ),
        "Approved intents stay in the revision workflow.",
    )
    return nodes


def plan_revision(record):
    return sha(dump(record))
