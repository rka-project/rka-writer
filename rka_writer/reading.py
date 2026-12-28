"""Private, read-only passage comparisons for the V0 operator."""

from difflib import SequenceMatcher

from .checks import check_document, impact
from .io_utils import read_json, sha


def _snapshot(meta, text):
    return {
        **meta["context"],
        "manuscript": meta["manuscript"],
        "source_sha256": sha(text.encode()),
        "rules_sha256": meta["rules"],
    }


def _signature(row):
    # Equal prose under a new intent version or paragraph is still worth seeing.
    return row["intent_id"], row["version"], row["paragraph_id"], row["visible"]


def _sentence(row):
    return {
        k: row[k] for k in ("intent_id", "version", "paragraph_id", "line", "visible")
    }


def _changes(before, after):
    """Group edits in reading order without guessing semantic lineage."""
    old, new = before["sentences"], after["sentences"]
    matching = SequenceMatcher(
        a=list(map(_signature, old)), b=list(map(_signature, new)), autojunk=False
    )
    return [
        {
            "before": [_sentence(row) for row in old[i:j]],
            "after": [_sentence(row) for row in new[k:l]],
            "next_sentence": _sentence(new[l]) if l < len(new) else None,
        }
        for op, i, j, k, l in matching.get_opcodes()
        if op != "equal"
    ]


def _other_files(earlier, current, manuscript):
    """Context may have changed even if the paragraph has identical wording."""
    before = read_json(earlier / "manifest.json")
    after = read_json(current / "manifest.json")
    names = (before.keys() | after.keys()) - {manuscript, "record.json"}
    return [
        {
            "path": name,
            "before_sha256": before.get(name),
            "after_sha256": after.get(name),
        }
        for name in sorted(names)
        if before.get(name) != after.get(name)
    ]


def comparison(reading, base, target, result):
    """Compare checked visible passages. Only the live check governs admission."""
    earlier, ref_meta, ref_text, ref_record = reading
    root, meta, text, record = base
    name = meta["manuscript"]
    original = check_document(ref_text, ref_record, filename=name)
    current = check_document(text, record, filename=name)
    report = {
        "reading": _snapshot(ref_meta, ref_text),
        "base": _snapshot(meta, text),
        "target_source_sha256": sha(target.encode()),
        "other_files_since_reading": _other_files(earlier, root, name),
        "rules_changed_since_reading": ref_meta["rules"] != meta["rules"],
        "coverage": (
            "Visible sentences, paragraph IDs and intent versions in one passage. "
            "Check earlier definitions, figures, external evidence and meaning manually."
        ),
        "unavailable": {
            label: sorted({issue["code"] for issue in view["issues"]})
            for label, view in (
                ("reading", original),
                ("base", current),
                ("target", result),
            )
            if view["issues"]
        },
        "base_to_target": None,
        "reading_to_target": None,
    }
    # An empty reader edition on a failed check is not evidence of deletion.
    if not report["unavailable"]:
        report.update(
            base_to_target=_changes(current, result),
            reading_to_target=_changes(original, result),
            record_impact_since_reading=impact(ref_record, record),
        )
    return report
