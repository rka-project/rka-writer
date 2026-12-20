"""Byte-preserving packet operations shared by the offline adapters."""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dump(obj) -> bytes:
    # Same encoding as Desk's frozen packet, including the final LF.
    return (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _bad_number(value):
    raise ValueError(f"invalid JSON number: {value}")


def read_json(path):
    path = Path(path)
    require(
        not path.is_symlink() and path.is_file(), f"expected regular file: {path.name}"
    )
    return json.loads(
        path.read_bytes().decode("utf-8"),
        object_pairs_hook=_pairs,
        parse_constant=_bad_number,
    )


def identifier(name):
    require(
        isinstance(name, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._@:-]{0,127}", name),
        "invalid identifier",
    )
    return name


def inside(root, name):
    require(
        isinstance(name, str) and name and not re.search(r"[\\:\x00-\x1f]", name),
        "unsafe packet path",
    )
    path = Path(root)
    require(not path.is_symlink(), "symlink root")
    for part in name.split("/"):
        require(part not in ("", ".", ".."), "unsafe packet path")
        path = path / part
        require(not path.is_symlink(), f"symlink: {name}")
    return path


def manifest(root: Path) -> dict[str, str]:
    require(
        root.is_dir() and not root.is_symlink(), "missing or linked packet directory"
    )
    files = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        inside(root, name)
        require(
            ".git" not in path.relative_to(root).parts, "select a packet outside Git"
        )
        if path.is_dir():
            continue
        require(
            path.is_file() and path.stat().st_nlink == 1,
            f"non-regular or aliased file: {name}",
        )
        files[name] = sha(path.read_bytes())
    require(
        files and len({k.casefold() for k in files}) == len(files),
        "empty packet or ambiguous paths",
    )
    return files


def atomic(path: Path, data: bytes):
    """Publish a complete file under the workspace lock."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def artifact(root: Path, name: str, data: bytes):
    path = inside(root, name)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists():
        require(
            path.is_file() and path.read_bytes() == data,
            f"conflicting artifact: {name}",
        )
    else:
        atomic(path, data)
    return {"path": name, "sha256": sha(data)}
