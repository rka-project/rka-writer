"""Deterministic checks for annotated prose. No rendering, inference or writes."""

from __future__ import annotations

import re
from collections import Counter
from itertools import pairwise
from pathlib import Path

from .io_utils import dump, identifier

_ID = r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,127}"
_INTENT = re.compile(rf"writer-intent:\s*({_ID})@([1-9][0-9]*)\s*\|\s*(.+)")
_TEX_WRAPPER = re.compile(
    r"\\(?:documentclass(?:\[[^]]*\])?\{[\w-]+\}|(?:begin|end)\{document\})"
)
_END = re.compile(r"""(?:[.!?](?=[\s"'”’)\]]|$)|[。！？])["'”’)\]]*""")
_GLOSS = re.compile(r"\((?:e\.g|i\.e)\.(?=\s+[^()\s][^()]*\))", re.IGNORECASE)
_MD_HIDDEN = re.compile(r"[\[\]|\x60\\]|<[!/?A-Za-z]|-->|^(?:::|!|[>#%])|\{[.#]")
_NUMBER = re.compile(r"[+\-−]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")
_COMPARATOR = re.compile(
    r"(?:[<>=≤≥±~≈]+|\b(?:below|above|under|over|about|approximately|exactly|at least|"
    r"at most|up to|less than|more than|greater than|no (?:more|less) than))\s*$",
    re.IGNORECASE,
)
_PLANNED = re.compile(
    r"\b(?:plans?|planned|propose[ds]?|aims?|intend[s]?|will|would|shall)\b",
    re.IGNORECASE,
)
_PAST = re.compile(
    r"\b(?:measured|verified|observed|showed|demonstrated|achieved|proved|found|"
    r"confirmed|validated|established|completed|outperformed)\b",
    re.IGNORECASE,
)
_NEGATION = re.compile(r"\b(?:cannot|never|not|no|without)\b|n['’]t\b", re.IGNORECASE)


def _string(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected nonempty {label}")
    return value


def _ids(item, key):
    values = item.get(key, [])
    if not isinstance(values, list) or not all(
        isinstance(x, str) and x.strip() for x in values
    ):
        raise ValueError(f"Expected a list of strings for {key}")
    if len(values) != len(set(values)):
        raise ValueError(f"Duplicate entries in {key}")
    return values


def _key(item):
    if not isinstance(item, dict):
        raise TypeError("Expected an intent object")
    name, version = identifier(item.get("intent_id")), item.get("version")
    if type(version) is not int or version < 1:
        raise ValueError(f"Expected positive intent version for {name}")
    return name, version


def _has_text(value):
    return isinstance(value, str) and bool(value.strip())


def _parse(source, tex, issue):
    """Use the physical line layout as an explicit, auditable source map."""
    if not isinstance(source, str):
        raise TypeError("Source must be UTF-8 text")
    rows = []
    pending = None
    offset = 0
    ended = False
    wrapped = tex and re.search(
        r"(?m)^\s*\\(?:documentclass|begin\{document\}|end\{document\})", source
    )
    started = not wrapped
    for line, raw in enumerate(source.splitlines(keepends=True), 1):
        line_start = offset
        offset += len(raw.encode())
        text = raw.strip()
        if any(
            ord(c) < 32 and c not in "\r\n\t" or c in "\u2028\u2029\x85" for c in raw
        ):
            issue(
                "unsupported", "Use LF or CRLF line endings and plain text.", None, line
            )
        previous, pending = pending, None
        if previous and not text:
            issue(
                "intent_orphan",
                "The next line must be its sentence.",
                previous[0],
                line - 1,
            )
        if not text:
            continue
        comment = None
        if tex and text.startswith("%"):
            comment = text[1:].strip()
        elif not tex and text.startswith("<!--") and text.endswith("-->"):
            if "-->" in text[4:-3] or "<!--" in text[4:-3]:
                issue("unsupported", "Use one complete comment per line.", None, line)
            comment = text[4:-3].strip()
        if comment is not None or (tex and _TEX_WRAPPER.fullmatch(text)):
            if previous:
                issue(
                    "intent_orphan", "Missing adjacent sentence.", previous[0], line - 1
                )
            if comment is None:
                if text == r"\begin{document}" and not started:
                    started = True
                elif text == r"\end{document}" and started and not ended:
                    ended = True
                elif started or not text.startswith(r"\documentclass"):
                    issue("unsupported", "Check the TeX document wrappers.", None, line)
                continue
            match = _INTENT.fullmatch(comment)
            if match:
                name, version, annotation = match.groups()
                pending = (name, int(version), annotation, line_start)
            elif "writer-intent" in comment.casefold():
                issue(
                    "intent_malformed",
                    "Check the intent ID, version and description.",
                    None,
                    line,
                )
            continue
        if previous is None:
            issue(
                "intent_absent", "Prose needs an adjacent intent comment.", None, line
            )
            continue
        name, version, annotation, comment_start = previous
        if "writer-intent:" in text.casefold():
            issue("intent_malformed", "Place the intent on its own line.", name, line)
        if tex:
            text = re.split(r"(?<!\\)%", text, maxsplit=1)[0].rstrip()
            visible = re.sub(r"\\([%&#_$])", r"\1", text)
            unsupported = (
                not started
                or ended
                or "\\" in visible
                or bool(re.search(r"(?<!\\)[{}^$#&]|<!--|-->", text))
            )
        else:
            visible = text
            unsupported = bool(_MD_HIDDEN.search(text))
        if unsupported:
            issue(
                "unsupported",
                "Extract plain, visible prose before checking.",
                name,
                line,
            )
        # Only skip the period introducing a parenthetical gloss. Punctuation
        # in the gloss itself still counts, and source offsets stay untouched.
        gloss_periods = {m.end() - 1 for m in _GLOSS.finditer(visible)}
        ends = [m for m in _END.finditer(visible) if m.start() not in gloss_periods]
        if len(ends) != 1 or ends[0].end() != len(visible):
            issue(
                "sentence_count",
                "Expected one complete sentence on this line.",
                name,
                line,
            )
        start = line_start + len(raw[: len(raw) - len(raw.lstrip())].encode())
        rows.append(
            {
                "intent_id": name,
                "version": version,
                "line": line,
                "text": text,
                "visible": visible,
                "annotation": annotation,
                "comment_start": comment_start,
                "start": start,
                "end": start + len(text.encode()),
            }
        )
    if pending:
        issue("intent_orphan", "Intent at end of file has no sentence.", pending[0])
    if wrapped and not ended:
        issue("unsupported", "Incomplete TeX document wrappers.")
    if not rows:
        issue("no_sentences", "No annotated sentences found.")
    return rows


def _literal(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text) is not None


_CONDITION_START = re.compile(
    r"^(?:after|before|during|in|under|when|if|for|with|within|at|among|on|while|from)\s"
)


def _claim_phrase(text, key, phrase):
    """Moving a qualifier to the beginning can capitalize its first word."""
    if _literal(text, phrase):
        return True
    if key != "condition" or not _CONDITION_START.match(phrase):
        return False
    opening = phrase[0].upper() + phrase[1:]
    return re.match(re.escape(opening) + r"(?!\w)", text) is not None


def _relative_order(text, actor, obj):
    """Return order only for one unambiguous, non-overlapping pair."""
    positions = []
    for phrase in (actor, obj):
        hits = list(re.finditer(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))
        if len(hits) != 1:
            return None
        positions.append(hits[0])
    a, b = positions
    if a.end() <= b.start():
        return 1
    if b.end() <= a.start():
        return -1
    return None


def _compare_wording(row, previous, item, record):
    """Non-blocking reading prompts. These cues cannot establish semantic drift."""
    old, new = previous["visible"], row["visible"]
    if old == new:
        return
    if (
        not item.get("force")
        and _PLANNED.search(old)
        and not _PAST.search(old)
        and _PAST.search(new)
        and not _PLANNED.search(new)
    ):
        yield (
            "work_status",
            "Has a plan become a reported result? Check the evidence for completion.",
        )
    for key in _ids(item, "claim_ids"):
        claim = record.get("claims", {}).get(key)
        if not isinstance(claim, dict) or not claim:
            continue
        roles = (claim["actor"], claim["object"])
        before = _relative_order(old, *roles)
        if before and _relative_order(new, *roles) == -before:
            yield (
                "role_order",
                "The actor and object changed order. Check who acted and who was affected.",
            )
            break


_RANGE = re.compile(r"\s+to\s+|\s*–\s*")
_POSTFIX = re.compile(
    r"\s+(or more|or fewer|or less|exactly)\b(?=\s*[,.;:!?)]|\s*$)", re.IGNORECASE
)
_BOUNDS = {
    "or more": "at least",
    "or fewer": "at most",
    "or less": "at most",
    "exactly": "exactly",
}


def _observed_quantities(text, unit_pattern, declared):
    """Bind the visible quantities and identify adjacent range endpoints."""
    values, starts, postfixes = [], [], []
    remaining = Counter(declared)
    end = 0
    for token in _NUMBER.finditer(text):
        bound = _COMPARATOR.search(text, end, token.start())
        suffix = unit_pattern.match(text, token.end())
        unit = suffix[1] if suffix else None
        if values and unit and _RANGE.fullmatch(text, end, token.start()):
            lower, first_unit, comparator = values[-1]
            if first_unit is None or first_unit == unit:
                values[-1] = (lower, unit, comparator)
                starts.append(len(values) - 1)
        prefix = bound.group().strip().lower() if bound else ""
        postfix = _POSTFIX.match(text, suffix.end()) if suffix else None
        if postfix:
            bound_after = _BOUNDS[postfix[1].lower()]
            # A declared bound may be written after the unit. A legacy record
            # with no bound still needs a comparison against its prior wording.
            if not prefix and remaining[token.group(), unit, bound_after] > 0:
                prefix = bound_after
            elif prefix:
                prefix += " + " + bound_after
            else:
                postfixes.append((token.group(), unit, bound_after))
        observation = (token.group(), unit, prefix)
        remaining[observation] -= 1
        values.append(observation)
        end = suffix.end() if suffix else token.end()
    return values, starts, postfixes


def _range_pairs(values, starts):
    return [values[i : i + 2] for i in starts]


def _check_pairs(declared, observed, starts, flag):
    # Match disjoint declaration pairs before allowing other values to move.
    if any(b == a + 1 for a, b in pairwise(starts)):
        flag("quantity_changed", "A quantity cannot join two adjacent ranges.")
        return
    pos = 0
    for pair in _range_pairs(observed, starts):
        while pos + 1 < len(declared) and declared[pos : pos + 2] != pair:
            pos += 1
        if pos + 1 >= len(declared):
            flag("quantity_changed", "Declare both range endpoints in reading order.")
            return
        pos += 2


def _check_quantities(text, quantities, flag, previous=None):
    """Bind each digit occurrence once, including the exact unit and bound."""
    declared = []
    for item in quantities:
        if not isinstance(item, dict):
            raise TypeError("Expected a quantity object")
        value = _string(item.get("value"), "quantity value")
        unit = _string(item.get("unit"), "quantity unit")
        comparator = item.get("comparator", "")
        if not isinstance(comparator, str) or not _NUMBER.fullmatch(value):
            raise ValueError("Invalid quantity or comparator")
        if not _has_text(item.get("locator")):
            flag("quantity_locator", "Every quantity needs a source locator.")
        declared.append(
            (value, unit, _BOUNDS.get(comparator.lower(), comparator.lower()))
        )

    if declared:
        units = sorted({unit for _, unit, _ in declared}, key=len, reverse=True)
        unit_pattern = re.compile(
            r"\s*(" + "|".join(map(re.escape, units)) + r")(?![\w/])"
        )
        observed, starts, postfixes = _observed_quantities(text, unit_pattern, declared)
        expected, actual = Counter(declared), Counter(observed)
        if expected - actual:
            flag(
                "quantity_changed",
                "A declared value, comparator or unit is absent or changed.",
            )
        else:
            _check_pairs(declared, observed, starts, flag)
        if previous is not None and previous != text:
            prior = _observed_quantities(previous, unit_pattern, declared)
            if _range_pairs(*prior[:2]) != _range_pairs(observed, starts):
                flag("range_changed", "A numeric range changed. Review its endpoints.")
            if Counter(prior[2]) != Counter(postfixes):
                flag(
                    "quantity_changed",
                    "A qualifier after a quantity changed. Check the intended bound.",
                )
        unbound = actual - expected
    else:
        unbound = _NUMBER.search(text)
    if unbound:
        flag(
            "number_unbound", "A number has no matching declared quantity and locator."
        )


def _check_sentence(row, item, record, issue, previous=None):
    name, text = row["intent_id"], row["visible"]

    def flag(code, message):
        issue(code, message, name, row["line"])

    pid = item.get("paragraph_id", record.get("paragraph_id"))
    row["paragraph_id"] = pid
    paragraph = record.get("paragraphs", {}).get(pid, {})
    if not paragraph and pid == record.get("paragraph_id"):
        paragraph = record
    if not all(
        map(
            _has_text,
            (
                pid,
                paragraph.get("purpose"),
                paragraph.get("owner", record.get("owner")),
            ),
        )
    ):
        flag("paragraph", "Record the paragraph purpose and owner.")
    if not _has_text(item.get("text")):
        flag("intent_empty", "Missing intent text.")
    if "annotation" in item and item["annotation"] != row["annotation"]:
        flag(
            "annotation_changed",
            "The source intent description differs from the record.",
        )
    if item.get("force") == "planned" and (
        not _PLANNED.search(text) or _PAST.search(text)
    ):
        flag(
            "planned_force",
            "Planned work may have become a reported result. Review its force.",
        )
    if "locked_text" in item and row["text"] != item["locked_text"]:
        flag("locked_text", "An owner-locked sentence changed.")

    def resolve(field, collection):
        for key in _ids(item, field):
            value = record.get(collection, {}).get(key)
            if not isinstance(value, dict):
                flag("missing_dependency", f"Missing {collection} entry {key}.")
            else:
                yield value

    for term in resolve("term_lock_ids", "terms"):
        allowed = [_string(term.get("label"), "term label"), *_ids(term, "variants")]
        if not any(_literal(text, label) for label in allowed):
            flag("term_missing", "A locked term or its allowed variant is missing.")
        if any(_literal(text, label) for label in _ids(term, "forbidden")):
            flag("term_forbidden", "A forbidden alias appeared.")
    for evidence in resolve("evidence_use_ids", "evidence"):
        if not _has_text(evidence.get("locator")) or not _has_text(
            evidence.get("scope")
        ):
            flag("evidence_scope", "Record the evidence locator and scope.")
    quantities = _quantities(item).copy()
    # A sentence can rely on a publication claim without stating every
    # literal in it. Check identity and retain the link through remaps.
    if set(_ids(item, "claim_ids")) & set(_ids(item, "context_claim_ids")):
        flag("claim_role", "Specify one role for each claim in this sentence.")
    for claim in resolve("context_claim_ids", "claims"):
        if not _has_text(claim.get("statement")):
            flag(
                "claim_scope", "Identify the publication claim this sentence relies on."
            )
    for claim in resolve("claim_ids", "claims"):
        for key in ("actor", "condition", "object"):
            if not _claim_phrase(text, key, _string(claim.get(key), key)):
                flag("claim_changed", f"The declared {key} needs review.")
        quantities.extend(_quantities(claim))

    def parameters(example):
        params = example.get("parameters")
        if not isinstance(params, dict) or not params:
            raise ValueError("Expected named running-example parameters")
        for parameter in params.values():
            if not isinstance(parameter, dict):
                raise TypeError("Expected a parameter object")
            _string(parameter.get("value"), "parameter")
            yield parameter

    for example in resolve("example_ids", "examples"):
        for parameter in parameters(example):
            if "unit" in parameter:
                quantities.append(parameter)
            elif not _has_text(parameter.get("locator")) or not _literal(
                text, _string(parameter.get("value"), "parameter")
            ):
                flag(
                    "example_changed",
                    "An example parameter or its locator needs review.",
                )
    # A later inference can depend on the example without restating its values.
    if set(item.get("example_ids", [])) & set(_ids(item, "reuse_example_ids")):
        flag("example_role", "Choose setup or reuse for each example in this sentence.")
    for example in resolve("reuse_example_ids", "examples"):
        for parameter in parameters(example):
            if not _has_text(parameter.get("locator")):
                flag("example_locator", "A reused example needs a source locator.")
    for exhibit in resolve("exhibit_ids", "exhibits"):
        if exhibit.get("kind") not in ("figure", "table") or not all(
            _has_text(exhibit.get(field)) for field in ("label", "locator")
        ):
            flag("exhibit_reference", "Supply a figure or table label and locator.")
        if "path" in exhibit:
            _string(exhibit["path"], "exhibit path")
    _check_quantities(text, quantities, flag, previous)


def _quantities(owner):
    quantities = owner.get("quantities", [])
    if not isinstance(quantities, list):
        raise TypeError("Expected a list of quantities")
    return quantities


_DEPENDENCIES = {
    "claim_ids": "claims",
    "context_claim_ids": "claims",
    "example_ids": "examples",
    "reuse_example_ids": "examples",
    "exhibit_ids": "exhibits",
    "term_lock_ids": "terms",
    "evidence_use_ids": "evidence",
}


def _obligations(items):
    """A remap may redistribute constraints. Compare them over the whole group."""
    return (
        {
            field: {x for item in items for x in _ids(item, field)}
            for field in _DEPENDENCIES
        },
        sorted(dump(q) for item in items for q in _quantities(item)),
        {item.get("force") for item in items if item.get("force")},
    )


def _remap_history(old, current, remaps, intents, issue):
    """Rebuild expected order from intact keys and contiguous remap groups."""
    prior = [_key(row) for row in old]
    live = [_key(row) for row in current]
    if len({key[0] for key in prior}) != len(prior):
        issue("intent_duplicate", "Duplicate intents in baseline.")
    retired, added = set(), set()
    replacements = {}
    for remap in remaps:
        if not isinstance(remap, dict):
            raise TypeError("Expected a remap object")
        if not all(isinstance(remap.get(k), list) for k in ("retired", "retained_as")):
            raise ValueError("Remap intent groups must be lists")
        src = [_key(item) for item in remap.get("retired", [])]
        dst = [_key(item) for item in remap.get("retained_as", [])]
        operation = remap.get("operation")
        if not (
            (operation == "merged-from" and len(src) >= 2 and len(dst) == 1)
            or (operation == "split-from" and len(src) == 1 and len(dst) >= 2)
        ):
            issue("remap_shape", "Expected a many-to-one merge or one-to-many split.")
            continue
        if (
            len(set(src)) != len(src)
            or len(set(dst)) != len(dst)
            or retired.intersection(src)
            or added.intersection(dst)
            or any(key in prior for key in dst)
            or any(key in live for key in src)
            or src[0] not in prior
            or prior[prior.index(src[0]) : prior.index(src[0]) + len(src)] != src
        ):
            issue(
                "remap_lineage",
                "Specify fresh destinations and disjoint adjacent retirements.",
            )
            continue
        meaning = remap.get("meaning")
        if meaning not in ("changed", "asserted_preserved"):
            issue("remap_uncertain", "Resolve the impact of the remap before preview.")
        if meaning == "changed" and not _has_text(remap.get("decision_id")):
            issue("remap_decision", "The changed meaning requires a decision.")
        if any(intents.get(key, {}).get("locked_text") for key in src):
            issue("locked_text", "A remap would retire a locked sentence.")
        if meaning == "asserted_preserved" and all(key in intents for key in src + dst):
            before = _obligations([intents[key] for key in src])
            after = _obligations([intents[key] for key in dst])
            if before != after:
                issue(
                    "remap_obligations",
                    "The remap changed a declared dependency, quantity or force.",
                )
        retired.update(src)
        added.update(dst)
        replacements[src[0]] = dst
    expected = []
    for key in prior:
        if key in retired:
            expected.extend(replacements.get(key, []))
        else:
            expected.append(key)
    if expected != live:
        issue(
            "remap_required",
            "Intent versions or order changed without matching remaps.",
        )
    return retired


def _intents(record):
    if not isinstance(record, dict) or not isinstance(record.get("intents"), list):
        raise TypeError("Expected record.intents as a list")
    if record.get("paragraph_id") is not None:
        _string(record["paragraph_id"], "paragraph_id")
    for name in (
        "claims",
        "examples",
        "exhibits",
        "approvals",
        "terms",
        "evidence",
        "paragraphs",
    ):
        data = record.get(name, {})
        if not isinstance(data, dict) or not all(
            isinstance(x, dict) for x in data.values()
        ):
            raise ValueError(f"Expected record.{name} as an object")
    spans = record.get("locked_spans", [])
    if not isinstance(spans, list) or not all(
        isinstance(x, (dict, str)) for x in spans
    ):
        raise ValueError("Expected a list of locked passages")
    result = {}
    for item in record["intents"]:
        key = _key(item)
        for field in ("decision_id", "target", "paragraph_id", "force"):
            if field in item and item[field] is not None:
                _string(item[field], field)
        if key in result:
            raise ValueError("Duplicate intent version in record")
        result[key] = item
    return result


def impact(before: dict, after: dict) -> list[str]:
    """Return affected intent IDs without changing author decisions or prose."""

    def dependencies(record):
        result = {}
        for (name, version), item in _intents(record).items():
            pid = item.get("paragraph_id", record.get("paragraph_id"))
            deps = [item, record.get("approvals", {}).get(item.get("decision_id"))]
            paragraph = record.get("paragraphs", {}).get(pid)
            deps.extend([pid, paragraph, record.get("owner")])
            if paragraph is None:
                deps.append(record.get("purpose"))
            for field, collection in _DEPENDENCIES.items():
                deps.extend(
                    record.get(collection, {}).get(x) for x in _ids(item, field)
                )
            deps.append(
                [
                    span
                    for span in record.get("locked_spans", [])
                    if isinstance(span, str) or span.get("intent_id", name) == name
                ]
            )
            result[name, version] = deps
        return result

    old, new = dependencies(before), dependencies(after)
    return sorted(
        {key[0] for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
    )


def check_document(
    source: str,
    record: dict,
    *,
    filename: str,
    baseline: str | None = None,
    remaps: list | None = None,
) -> dict:
    """Check one selected source file and export a reader edition only on success."""
    ext = Path(filename).suffix.lower()
    if ext not in (".md", ".tex"):
        raise ValueError("Expected a Markdown or TeX source")
    issues = []
    prompts = []
    impacted = set()

    def issue(code, message, name=None, line=None):
        issues.append(
            {"code": code, "message": message, "intent_id": name, "line": line}
        )
        if name:
            impacted.add(name)

    rows = _parse(source, ext == ".tex", issue)
    old_rows = _parse(baseline, ext == ".tex", issue) if baseline is not None else []
    old = {_key(row): row for row in old_rows}
    intents = {
        key: item
        for key, item in _intents(record).items()
        if item.get("target", filename) == filename
    }
    style = record.get("style", "")
    if (
        not isinstance(style, str)
        or len(style.splitlines()) > 1
        or "\n" in style
        or "\r" in style
    ):
        issue("style_length", "Keep style guidance on one line.")
    seen = set()
    names = set()
    for row in rows:
        key = _key(row)
        name = row["intent_id"]
        if name in names:
            issue(
                "intent_duplicate",
                "A live intent must identify exactly one sentence.",
                name,
                row["line"],
            )
        seen.add(key)
        names.add(name)
        item = intents.get(key)
        if item is None or item.get("status") == "retired":
            issue(
                "intent_unknown",
                "Unbound or retired intent version.",
                name,
                row["line"],
            )
            continue
        _check_sentence(row, item, record, issue, old.get(key, {}).get("visible"))
        if key in old:
            for code, message in _compare_wording(row, old[key], item, record):
                prompts.append(
                    {
                        "code": code,
                        "message": message,
                        "intent_id": name,
                        "line": row["line"],
                    }
                )

    retired = set()
    remaps = record.get("remaps", []) if remaps is None else remaps
    if not isinstance(remaps, list):
        raise TypeError("Expected a list of remaps")
    if baseline is not None:
        retired = _remap_history(old_rows, rows, remaps, intents, issue)
        if not remaps and set(old) == seen:
            for previous, row in zip(old_rows, rows):
                if _key(previous) != _key(row):
                    impacted.add(row["intent_id"])
        for row in rows:
            previous = old.get(_key(row))
            if not previous or row["text"] != previous["text"]:
                impacted.add(row["intent_id"])
            if previous and len(_NEGATION.findall(previous["visible"])) != len(
                _NEGATION.findall(row["visible"])
            ):
                issue(
                    "negation_changed",
                    "An explicit negation changed. Review polarity and scope.",
                    row["intent_id"],
                    row["line"],
                )
            if previous and row["annotation"] != previous["annotation"]:
                issue(
                    "annotation_changed",
                    "Intent annotation changed without a new version.",
                    row["intent_id"],
                )
        for key in old.keys() - seen:
            impacted.add(key[0])
            if key not in retired:
                issue("intent_deleted", "A prior intent comment is missing.", key[0])
    elif remaps:
        issue("remap_baseline", "A remap requires the original source.")
    for key, item in intents.items():
        if key not in seen | retired and item.get("status") != "retired":
            issue(
                "intent_missing",
                "A recorded intent is absent from the manuscript.",
                key[0],
            )

    for span in record.get("locked_spans", []):
        if isinstance(span, str):
            span = {"text": span}
        if not isinstance(span, dict):
            raise TypeError("Expected locked spans as strings or objects")
        if span.get("target", filename) != filename:
            continue
        text, name = _string(span.get("text"), "locked text"), span.get("intent_id")

        def count(entries, text=text, name=name):
            return sum(
                row["text"].count(text)
                for row in entries
                if not name or row["intent_id"] == name
            )

        if count(rows) != 1 or (baseline is not None and count(old_rows) != 1):
            issue("locked_span", "A locked passage is missing or ambiguous.", name)

    reader = []
    for i, row in enumerate(rows):
        if i and row.get("paragraph_id") != rows[i - 1].get("paragraph_id"):
            reader.append("")
        reader.append(row["visible"])
    return {
        "issues": issues,
        **({"review_prompts": prompts} if prompts else {}),
        "sentences": rows,
        "impacted": sorted(impacted),
        "reader_text": "" if issues else "\n".join(reader) + "\n",
    }
