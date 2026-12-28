"""Conservative checks for labelled TeX figures inside a frozen packet.

Only literal, in-packet evidence is used. Never expand macros, follow input
directives, execute TeX or treat these observations as a rendering check.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from .io_utils import dump, inside, require, sha

_LABEL = re.compile(r"fig:[A-Za-z0-9_.:-]+")
_ASSET = re.compile(r"[A-Za-z0-9._/-]+\.(?:pdf|svg|png|jpeg|jpg|eps)", re.IGNORECASE)
_GRAPHIC = re.compile(r"\\includegraphics\*?\s*(?:\[[^{}\]]*\]\s*)?\{([^{}]+)\}")
_BEGIN = re.compile(r"\\begin\s*\{(figure\*?)\}(?:\[.*?\])?")
_END = re.compile(r"\\end\s*\{figure\*?\}")
_STANDARD_LABEL = re.compile(r"\\label\s*\{([^{}]+)\}")
_COMMAND = re.compile(r"\\([a-zA-Z]+)\*?(?:\[[^{}\]]*\])?")
# A plain \ref{fig:x} in text does not place an exhibit.
_REFERENCES = frozenset({"ref", "pageref", "autoref", "cref", "Cref", "eqref", "label"})


def _arguments(line):
    """Top-level braced arguments of one simple, single-line wrapper."""
    head = _COMMAND.match(line)
    if not head or head[1] in _REFERENCES:
        return []
    args = []
    depth = 0
    start = None
    escaped = False
    for index in range(head.end(), len(line)):
        c = line[index]
        if escaped:
            escaped = False
        elif c == "\\":
            escaped = True
        elif c == "{":
            if not depth:
                start = index + 1
            depth += 1
        elif c == "}":
            depth -= 1
            if not depth and start is not None:
                args.append(line[start:index].strip())
            if depth < 0:
                return []
        elif not depth and not c.isspace():
            return []
    return [] if depth else args


def _calls(text, label):
    block = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = re.split(r"(?<!\\)%", raw, maxsplit=1)[0].strip()
        if not line:
            continue
        if _BEGIN.search(line):
            block = []
        if block is not None:
            block.append(line)
            if _END.search(line):
                body = " ".join(block)
                labels = _STANDARD_LABEL.findall(body)
                if label in labels:
                    graphics = _GRAPHIC.findall(body)
                    valid = len(labels) == len(graphics) == 1
                    yield n, graphics[0] if valid else None
                block = None
        elif label in line:
            args = _arguments(line)
            if args and args[-1] == label:
                files = [a for a in args[:-1] if _ASSET.fullmatch(a)]
                yield n, files[0] if len(files) == 1 else None
            elif label in _STANDARD_LABEL.findall(line):
                yield n, None
    if block and label in _STANDARD_LABEL.findall(" ".join(block)):
        yield n, None


def _resolve(name, source, registered, files):
    """Match explicit manifest paths, never pick one of several possible assets."""
    if (
        not name
        or not _ASSET.fullmatch(name)
        or any(p in ("", ".", "..") for p in name.split("/"))
    ):
        return None
    candidates = {name, str(PurePosixPath(source).parent / name)}
    if "/" not in name:
        candidates.add(str(PurePosixPath(registered).parent / name))
    matches = sorted(candidates & files.keys())
    return matches[0] if len(matches) == 1 else None


def _sites(root, files, exhibit):
    registered = exhibit.get("path")
    label = exhibit.get("locator")
    if not registered or not isinstance(label, str) or not _LABEL.fullmatch(label):
        return []
    hits = []
    for path, expected in sorted(files.items()):
        if not path.endswith(".tex"):
            continue
        file = inside(root, path)
        require(
            file.stat().st_size <= 4 * 1024 * 1024,
            "Inspect large TeX files separately.",
        )
        raw = file.read_bytes()
        require(sha(raw) == expected, "Figure source changed during review.")
        for line, literal in _calls(raw.decode("utf-8"), label):
            selected = _resolve(literal, path, registered, files)
            hits.append(
                {
                    "source": path,
                    "line": line,
                    "reference": literal,
                    "path": selected,
                    "sha256": files.get(selected),
                    "source_sha256": expected,
                }
            )
    return hits


def compare_use(exhibit, old_packet, old_files, new_packet, new_files):
    """Compare the same recorded label on both sides, even if its declaration changes."""
    old = _sites(old_packet, old_files, exhibit)
    new = _sites(new_packet, new_files, exhibit)
    if not old and not new:
        return None
    if not new:
        issue = "The previous figure placement is missing."
    elif len(new) != 1 or len(old) > 1:
        issue = "Several placements use this figure label."
    elif not new[0]["path"] or (old and not old[0]["path"]):
        issue = "The figure reference cannot be resolved to one packet file."
    elif new[0]["path"] != exhibit["path"] or (
        old and old[0]["path"] != new[0]["path"]
    ):
        issue = "The labelled figure selects a different file."
    elif old and old[0]["source"] != new[0]["source"]:
        issue = "The labelled figure moved to another source file."
    elif old and old[0]["sha256"] != new[0]["sha256"]:
        issue = "The selected artwork changed."
    else:
        return None
    # A retained unresolved placement must not cause infinite review of
    # unchanged bytes after an explicit decision on the previous snapshot.
    if old == new:
        return None
    change = {"reason": issue, "label": exhibit["locator"], "before": old, "after": new}
    if not new:
        # A missing placement has no hit whose hash could bind the decision.
        # The negative finding covers the TeX sources actually checked.
        change["checked_sources_sha256"] = sha(
            dump({k: v for k, v in new_files.items() if k.endswith(".tex")})
        )
    return change
