"""Read only the narrow, public Core contract. No provider access or write paths."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPException
from urllib.parse import quote, urlencode, urlsplit

from ..io_utils import _bad_number, _pairs, require, sha

ROUTES = {
    "journal": "notes",
    "claim": "claims",
    "observation": "experiment-observations",
    "decision": "decisions",
    "literature": "literature",
}
CAP = 2 * 1024 * 1024
PAGE = 24
PREFIX = {
    "journal": "jrn_",
    "claim": "clm_",
    "observation": "obs_",
    "decision": "dec_",
    "literature": "lit_",
}


class Unavailable(Exception):
    """The requested evidence could not be read or verified."""


def resource_id(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._:-]{0,127}", value),
        "Invalid Core identifier.",
    )
    return value


def now():
    return datetime.now(UTC).isoformat(timespec="microseconds")


def parse(raw):
    return json.loads(
        raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_bad_number
    )


def _check(condition):
    if not condition:
        raise Unavailable(
            "Unexpected Core response. Check the project and Core version."
        )


def _scoped(item, project):
    """A verification pack may include rows without a project field."""
    if isinstance(item, dict):
        _check(item.get("project_id", project) == project)
        for value in item.values():
            _scoped(value, project)
    elif isinstance(item, list):
        for value in item:
            _scoped(value, project)


def _text(value):
    return str(value or "").strip()


def title(kind, row):
    fields = {
        "journal": ("summary", "content"),
        "claim": ("content",),
        "observation": ("name",),
        "literature": ("title",),
        "decision": ("question",),
    }
    return next(
        (_text(row.get(k)) for k in fields[kind] if _text(row.get(k))), row["id"]
    )


def summary(kind, row):
    fields = {
        "journal": ("content",),
        "claim": ("claim_type", "evidence_status", "scope_readiness"),
        "observation": ("summary", "value_text", "uncertainty_note"),
        "decision": ("chosen", "rationale"),
        "literature": ("venue", "year", "abstract"),
    }
    return " · ".join(
        _text(row.get(key)) for key in fields[kind] if _text(row.get(key))
    )


def signal(kind, row):
    if "retracted" in (row.get("status"), row.get("confidence")):
        return "retracted"
    if row.get("superseded_by") or "superseded" in (
        row.get("status"),
        row.get("confidence"),
    ):
        return "superseded"
    if kind == "claim":
        if row.get("stale") or not (row.get("currentness") or {}).get("is_current"):
            return "needs review"
        if row.get("contradicted"):
            return "contradicted"
        return row.get("evidence_status", "unassessed")
    if kind == "observation":
        return (row.get("audit") or {}).get("status", "unverified")
    return row.get("status", "unknown")


def describe(kind, row):
    return {
        "id": row["id"],
        "kind": kind,
        "label": title(kind, row)[:260],
        "summary": summary(kind, row)[:220],
        "status": signal(kind, row),
        "created_at": row.get("created_at"),
        "date": row.get("updated_at")
        or row.get("observed_at")
        or row.get("created_at"),
        "type": row.get("type") or row.get("claim_type") or row.get("kind"),
        "attribution": row.get("decided_by")
        if kind == "decision"
        else row.get("source"),
    }


def details(kind, row):
    fields = {
        "journal": (
            "content",
            "type",
            "summary",
            "confidence",
            "source",
            "status",
            "superseded_by",
            "pinned",
            "tags",
            "related_decisions",
            "verbatim_input",
        ),
        "claim": (
            "content",
            "claim_type",
            "source_entry_id",
            "currentness",
            "scope_revision",
            "scope_readiness",
            "scope_contract",
            "scope_findings",
            "verified",
            "contradicted",
            "stale",
            "evidence_status",
        ),
        "observation": (
            "summary",
            "name",
            "value_text",
            "value_real",
            "unit",
            "direction",
            "sample_size",
            "uncertainty_note",
            "run_id",
            "audit",
            "locators",
            "claim_relations",
        ),
        "decision": (
            "question",
            "chosen",
            "rationale",
            "decided_by",
            "related_journal",
            "status",
            "assumptions",
            "superseded_by",
            "scope_version",
        ),
        "literature": (
            "title",
            "authors",
            "year",
            "doi",
            "venue",
            "abstract",
            "key_findings",
            "status",
        ),
    }
    return {key: row[key] for key in fields[kind] if row.get(key) is not None}


@dataclass(frozen=True)
class Source:
    kind: str
    raw: bytes
    row: dict
    fetched: str

    def view(self):
        return {
            **describe(self.kind, self.row),
            "retrieved_at": self.fetched,
            "sha256": sha(self.raw),
            "fields": details(self.kind, self.row),
        }


class Core:
    """Loopback, fixed endpoint set. Do not follow redirects or environment proxies."""

    def __init__(self, base="http://127.0.0.1:9712", timeout=5):
        addr = urlsplit(base)
        require(
            addr.scheme == "http"
            and addr.hostname in {"127.0.0.1", "localhost", "::1"}
            and not addr.username
            and not addr.password
            and addr.path in ("", "/", "/api", "/api/")
            and not addr.query
            and not addr.fragment
            and addr.port,
            "Select a loopback Core URL with an explicit port.",
        )
        self.host, self.port, self.timeout = addr.hostname, addr.port, timeout
        self.origin = (
            f"http://{'[::1]' if self.host == '::1' else self.host}:{addr.port}"
        )

    def _read(self, path, project=None, params=None, *, pack=None, max_bytes=CAP):
        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if project:
            headers["X-RKA-Project"] = resource_id(project)
        if params:
            path += "?" + urlencode(params)
        conn = HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            if pack is None:
                conn.request("GET", "/api/" + path, headers=headers)
            else:
                # Core defines this selector-only POST as read-only. No angle
                # queries, text search, arbitrary payloads or model dispatch.
                require(
                    path == "graph/claim-verification-pack" and project,
                    "Unknown Core read.",
                )
                headers["Content-Type"] = "application/json"
                conn.request(
                    "POST",
                    "/api/" + path,
                    body=json.dumps({"claim_ids": [resource_id(pack)], "limit": 1}),
                    headers=headers,
                )
            resp = conn.getresponse()
            if resp.status != 200:
                raise Unavailable(
                    f"Core returned HTTP {resp.status}. No record was selected."
                )
            raw = resp.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise Unavailable("Core response exceeds the local preview limit.")
            return raw, parse(raw)
        except (OSError, HTTPException, ValueError, RecursionError):
            raise Unavailable(
                "Core is unavailable or returned unreadable data. Saved work remains local."
            ) from None
        finally:
            conn.close()

    def capabilities(self):
        _, info = self._read("capabilities")
        _check(isinstance(info, dict) and isinstance(info.get("core"), dict))
        core = info["core"]
        _check(
            core.get("name") == "rka-core"
            and "rka-core/v1"
            in [core.get("contract"), *core.get("supported_contracts", [])]
        )
        emb = info.get("embedding") or {}
        return {
            "version": core.get("version"),
            "search": emb.get("search_mode", "unknown"),
            "index": emb.get("index_status"),
            "origin": self.origin,
        }

    def projects(self):
        caps = self.capabilities()
        _, rows = self._read("projects")
        _check(
            isinstance(rows, list)
            and all(isinstance(r, dict) and r.get("name") for r in rows)
        )
        result = [{"id": resource_id(r["id"]), "name": r["name"]} for r in rows]
        _check(len({r["id"] for r in result}) == len(result))
        return {**caps, "projects": result}

    def project(self, pid):
        resource_id(pid)
        item = next((p for p in self.projects()["projects"] if p["id"] == pid), None)
        require(item is not None, "Choose a project from the connected Core.")
        return item

    def questions(self, project):
        """Map entries have no project IDs. Display only resolved, current decisions."""
        self.project(project)
        _, info = self._read("research-map", project)
        _check(
            isinstance(info, dict) and isinstance(info.get("research_questions"), list)
        )
        result = []
        seen = set()
        for item in info["research_questions"][:40]:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("id"), str)
                or item["id"] in seen
            ):
                continue
            seen.add(item["id"])
            try:
                observed = self.fetch(project, "decision", item["id"])
            except (Unavailable, ValueError):
                continue
            if (
                observed.row.get("kind") == "research_question"
                and signal("decision", observed.row) == "active"
                and isinstance(observed.row.get("question"), str)
                and observed.row["question"].strip()
            ):
                result.append(
                    {
                        "id": observed.row["id"],
                        "question": observed.row["question"],
                        "digest": sha(observed.raw),
                    }
                )
        return {"items": result, "limited": len(info["research_questions"]) > 40}

    def _check(self, project, kind, row, key=None):
        _check(
            isinstance(row, dict) and row.get("project_id") == project and row.get("id")
        )
        resource_id(row["id"])
        _check(row["id"].startswith(PREFIX[kind]))
        _check(key is None or row["id"] == key)
        if kind == "claim":
            sub = row.get("scope_contract")
            if sub:
                _check(
                    isinstance(sub, dict)
                    and sub.get("project_id") == project
                    and sub.get("claim_id") == row["id"]
                )
        if kind == "observation":
            for field in ("locators", "claim_relations"):
                _check(
                    all(
                        r.get("project_id") == project
                        and r.get("observation_id") == row["id"]
                        for r in row.get(field, [])
                    )
                )

    def browse(
        self,
        project,
        kind,
        *,
        offset=0,
        query="",
        claim=None,
        journal=None,
        researcher=False,
    ):
        resource_id(project)
        require(
            type(researcher) is bool and (not researcher or kind == "journal"),
            "Researcher input is a journal filter.",
        )
        require(
            kind in ROUTES and type(offset) is int and 0 <= offset <= 10_000_000,
            "Invalid source page.",
        )
        require(
            isinstance(query, str) and len(query) <= 256, "Shorten the search text."
        )
        if claim is not None:
            require(
                kind == "observation"
                and resource_id(claim).startswith(PREFIX["claim"]),
                "Choose evidence to filter by claim.",
            )
            self.fetch(project, "claim", claim)
        if journal is not None:
            require(
                kind == "claim" and resource_id(journal).startswith(PREFIX["journal"]),
                "Choose claims to filter by journal.",
            )
            self.fetch(project, "journal", journal)
        if (
            not offset
            and not claim
            and not journal
            and re.fullmatch(r"(jrn|clm|obs|dec|lit)_[A-Za-z0-9]{26}", query.strip())
        ) and query.strip().startswith(PREFIX[kind]):
            direct = self.fetch(project, kind, query.strip())
            return {
                "rows": [describe(kind, direct.row)]
                if not researcher or direct.row.get("source") == "pi"
                else [],
                "next": None,
                "scanned": 1,
            }
        terms = query.casefold().split()
        hits = []
        cursor = offset
        exhausted = False
        # One bounded, deterministic lexical pass over public list pages.
        # Search terms stay in Writer. Stop before the first unreturned hit.
        for _ in range(6 if terms else 1):
            params = {"offset": cursor, "limit": PAGE + 1}
            if researcher:
                params["source"] = "pi"
            if claim:
                params["claim_id"] = claim
            if journal:
                params["source_entry_id"] = journal
            _, rows = self._read(ROUTES[kind], project, params, max_bytes=8 * CAP)
            _check(isinstance(rows, list) and len(rows) <= PAGE + 1)
            for row in rows:
                self._check(project, kind, row)
                if journal:
                    _check(row.get("source_entry_id") == journal)
                # Observation list rows omit relations. The public claim_id
                # filter narrows this list. Recheck on the selected detail.
            for row in rows:
                if len(hits) == PAGE:
                    return {"rows": hits, "next": cursor, "scanned": cursor - offset}
                if researcher and row.get("source") != "pi":
                    cursor += 1
                    continue
                corpus = " ".join(
                    [
                        row["id"],
                        title(kind, row),
                        summary(kind, row),
                        _text(row.get("verbatim_input")) if kind == "journal" else "",
                        _text(row.get("tags")),
                    ]
                ).casefold()
                if all(word in corpus for word in terms):
                    hits.append(describe(kind, row))
                cursor += 1
            if len(rows) < PAGE + 1:
                exhausted = True
                break
        return {
            "rows": hits,
            "next": None if exhausted else cursor,
            "scanned": cursor - offset,
        }

    def journal_mentions(self, project, key, *, offset=0):
        """Explicit text references only. A mention cannot retire another record."""
        require(
            resource_id(key).startswith(PREFIX["journal"]), "Choose a journal entry."
        )
        require(
            type(offset) is int and 0 <= offset <= 10_000_000, "Invalid source page."
        )
        self.fetch(project, "journal", key)
        pattern = re.compile(r"(?<![\w-])" + re.escape(key) + r"(?![\w-])")
        hits = []
        cursor = offset
        for _ in range(6):
            _, rows = self._read(
                ROUTES["journal"],
                project,
                {"offset": cursor, "limit": PAGE + 1},
                max_bytes=8 * CAP,
            )
            _check(isinstance(rows, list) and len(rows) <= PAGE + 1)
            for row in rows:
                self._check(project, "journal", row)
            for row in rows:
                if len(hits) == PAGE:
                    return {"rows": hits, "next": cursor, "scanned": cursor - offset}
                cursor += 1
                if row["id"] == key:
                    continue
                for field in ("content", "verbatim_input", "summary"):
                    value = _text(row.get(field))
                    hit = pattern.search(value)
                    if hit:
                        hits.append(
                            {
                                **describe("journal", row),
                                "excerpt": value[
                                    max(0, hit.start() - 125) : hit.end() + 100
                                ],
                                "field": field,
                            }
                        )
                        break
            if len(rows) < PAGE + 1:
                return {"rows": hits, "next": None, "scanned": cursor - offset}
        return {"rows": hits, "next": cursor, "scanned": cursor - offset}

    def changes(self, project, cursor=None):
        """A bounded, scoped change signal for an open paper. No automatic adoption."""
        resource_id(project)
        require(
            cursor is None or (type(cursor) is int and cursor >= 0),
            "Invalid change cursor.",
        )
        params = {"cursor": cursor or 0, "limit": 1 if cursor is None else 100}
        _, page = self._read("changes", project, params)
        _check(
            isinstance(page, dict)
            and page.get("project_id") == project
            and page.get("schema_version") == "rka-change-cursor/v1"
            and page.get("from_cursor") == params["cursor"]
            and type(page.get("latest_cursor")) is int
            and type(page.get("next_cursor")) is int
            and type(page.get("has_more")) is bool
            and isinstance(page.get("changes"), list)
        )
        observed = params["cursor"]
        for event in page["changes"]:
            _check(
                event["project_id"] == project
                and type(event["cursor"]) is int
                and event["cursor"] > observed
            )
            observed = event["cursor"]
        _check(
            page["next_cursor"] == observed
            and (not page["has_more"] or observed > params["cursor"])
        )
        return {
            "latest": page["latest_cursor"],
            "next": observed,
            "more": page["has_more"],
            "changes": [
                {
                    "type": item["entity_type"],
                    "id": item["entity_id"],
                    "time": item["changed_at"],
                    "related_id": item.get("related_entity_id"),
                    "operation": item["operation"],
                }
                for item in page["changes"]
            ],
        }

    def fetch(self, project, kind, key):
        resource_id(project)
        require(kind in ROUTES, "Unknown source kind.")
        raw, row = self._read(
            ROUTES[kind] + "/" + quote(resource_id(key), safe=""), project
        )
        self._check(project, kind, row, key)
        return Source(kind, raw, row, now())

    def verification(self, project, key, claim=None):
        resource_id(project)
        raw, body = self._read("graph/claim-verification-pack", project, pack=key)
        _check(
            isinstance(body, dict)
            and body.get("project_id") == project
            and body.get("truncated") is False
            and not body.get("not_found")
            and len(body.get("claims", [])) == 1
        )
        item = body["claims"][0]
        _check(
            isinstance(item, dict)
            and isinstance(item.get("claim"), dict)
            and item["claim"].get("id") == key
        )
        _scoped(item, project)
        if claim is not None:
            for name in ("source_entry_id", "content"):
                if name in item["claim"]:
                    _check(item["claim"][name] == claim.get(name))
        return raw, {
            k: item.get(k, [])
            for k in ("evidence", "warnings", "contradictions", "review_flags")
        }

    def bundle(self, project, kind, key):
        main = self.fetch(project, kind, key)
        records = [main]
        verification = None
        if kind == "claim":
            journal = self.fetch(project, "journal", main.row.get("source_entry_id"))
            records.insert(0, journal)
            try:
                raw, info = self.verification(project, key, main.row)
                verification = {**info, "sha256": sha(raw)}
            except Unavailable:
                verification = {"unavailable": True}
        return records, verification
