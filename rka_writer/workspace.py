"""One local paper, ordered immutable events, and frozen revision packets."""

import fcntl
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from jsonschema import Draft202012Validator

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

SCHEMA = (
    Path(__file__).resolve().parents[1]
    / "docs/contracts/revision-handoff-v1/handoff.schema.json"
)
SCHEMA_SHA = sha(SCHEMA.read_bytes())
VALIDATOR = Draft202012Validator(read_json(SCHEMA))
PRODUCERS = {
    entry["properties"]["kind"]["const"]: entry["properties"]["producer"]["const"]
    for entry in VALIDATOR.schema["oneOf"]
}
VERSION = "rka.revision-handoff/1"


def source_name(packet):
    record = read_json(packet / "record.json")
    if record.get("plan") and "manuscript" in record and record["manuscript"] is None:
        require(
            not any((packet / name).exists() for name in ("main.tex", "main.md")),
            "select the existing source or move it outside the planning packet",
        )
        return None
    name = record.get(
        "manuscript", "main.tex" if (packet / "main.tex").is_file() else "main.md"
    )
    require(
        isinstance(name, str)
        and name.endswith((".tex", ".md"))
        and inside(packet, name).is_file(),
        "select a TeX or Markdown manuscript",
    )
    return name


def validate_event(event):
    error = next(VALIDATOR.iter_errors(event), None)
    if error:
        # Do not put a whole packet or manuscript in an error message.
        raise ValueError(f"invalid handoff at {error.json_path} ({error.validator})")


def request_heads(events):
    return {e["payload"]["request_id"]: e for e in events if e["kind"] == "request"}


class Workspace:
    def __init__(self, path):
        self.path = Path(path).absolute()
        require(not self.path.is_symlink(), "linked workspace")

    @classmethod
    def create(
        cls,
        path,
        project_id,
        paper_id,
        core_project_id=None,
        *,
        question=None,
        audience="",
    ):
        ws = cls(path)
        require(
            question is None or isinstance(question, str) and question.strip(),
            "state a research question",
        )
        require(
            not audience or question is not None,
            "supply the question with the audience",
        )
        base = {"project_id": identifier(project_id), "paper_id": identifier(paper_id)}
        if core_project_id is not None:
            base["core_project_id"] = identifier(core_project_id)
        require(
            not any((p / ".git").exists() for p in ws.path.resolve().parents),
            "keep the private workspace outside Git",
        )
        ws.path.mkdir(mode=0o700, parents=True, exist_ok=False)
        for name in ("rounds", "packet"):
            (ws.path / name).mkdir(mode=0o700)
        atomic(ws.path / ".gitignore", b"*\n")
        atomic(
            ws.path / "CURRENT.md",
            b"# Current rules\n\nPreserve approved scope and human edits. Review impact before editing.\n",
        )
        atomic(
            ws.path / "PROTOCOL.md",
            (Path(__file__).with_name("PROTOCOL.md")).read_bytes(),
        )
        atomic(
            ws.path / "packet/record.json",
            dump(
                {
                    **(
                        {
                            "manuscript": None,
                            "plan": {
                                "question": question,
                                "audience": audience,
                                "outline": [],
                                "claim_sources": {},
                            },
                            "paragraphs": {},
                        }
                        if question is not None
                        else {"paragraph_id": "p1", "purpose": ""}
                    ),
                    "owner": "",
                    "style": "",
                    "claims": {},
                    "examples": {},
                    "exhibits": {},
                    "locked_spans": [],
                    "terms": {},
                    "evidence": {},
                    "intents": [],
                    "approvals": {},
                }
            ),
        )
        atomic(ws.path / "ledger.json", dump({"rounds": [], "events": [], "debt": []}))
        atomic(
            ws.path / "writer.json",
            dump({**base, "schema_version": VERSION, "schema_sha256": SCHEMA_SHA}),
        )
        return ws

    @contextmanager
    def _lock(self):
        with inside(self.path, ".writer.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            config = read_json(self.path / "writer.json")
            require(
                config.pop("schema_version") == VERSION
                and config.pop("schema_sha256") == SCHEMA_SHA,
                "workspace schema changed; review migration first",
            )
            state = read_json(self.path / "ledger.json")
            if (
                "research" in state
                and inside(self.path, ".research-pending.json").exists()
            ):
                from .workbench.store import recover

                state = recover(self, state)
            yield config, state

    def freeze(
        self,
        packet,
        round_id,
        base_revision,
        *,
        previous=None,
        exhibit_review=None,
        from_feedback=None,
        expected_research_head=None,
    ):
        packet = Path(packet).absolute()
        identifier(round_id)
        require(
            isinstance(base_revision, str) and base_revision.strip(),
            "missing base revision",
        )
        require(
            self.path.resolve() != packet.resolve()
            and packet.resolve() not in self.path.resolve().parents,
            "packet cannot contain the workspace",
        )
        with self._lock() as (config, state):
            if expected_research_head is not None:
                require(
                    state["research"]["branches"]["main"]["head"]
                    == expected_research_head,
                    "Plan changed before the snapshot. Review the current main version.",
                )
            current = (
                state["rounds"][-1]["context"]["round_id"] if state["rounds"] else None
            )
            require(previous == current, "stale round head; supply the latest round ID")
            if state["rounds"]:
                existing = Session(self.path, config, state)
            else:
                require(not from_feedback, "no prior round for feedback")
            deliveries = {
                e["payload"]["delivery_id"]: e["payload"]["state"]
                for e in state["events"]
                if e["kind"] == "delivery"
            }
            require(
                not set(deliveries.values()) & {"pending", "unknown"},
                "reconcile outstanding deliveries before freezing another round",
            )
            rounds = inside(self.path, "rounds")
            require(
                rounds.resolve() not in packet.resolve().parents
                and rounds.resolve() != packet.resolve(),
                "use a separate working packet",
            )
            require(
                inside(packet, "record.json").stat().st_size <= 262144,
                "record exceeds 256 KiB; prune obsolete detail",
            )
            files = manifest(packet)
            if expected_research_head is not None:
                revision = state["research"]["versions"][expected_research_head]
                require(
                    files["record.json"] == revision["record"],
                    "Main plan was edited outside Writer. Preserve the edits before proceeding.",
                )
                require(
                    all(
                        files.get(k) == v for k, v in revision.get("files", {}).items()
                    ),
                    "A linked file changed before the snapshot. Reopen Main and review the file.",
                )
            name = source_name(packet)
            record = read_json(packet / "record.json")
            rules = inside(self.path, "CURRENT.md").read_bytes()
            require(
                rules.strip() and len(rules) <= 8192,
                "rewrite current rules within 8 KiB",
            )
            if "plan" in record:
                from .graph import project

                project(record, files, packet=packet)
            visual = []
            if current:
                from .graph import exhibit_changes
                from .workflow import affected_since

                old = inside(rounds, current)
                visual = exhibit_changes(
                    read_json(old / "packet/record.json"),
                    read_json(old / "manifest.json"),
                    record,
                    files,
                    context=existing.context,
                    packets=(old / "packet", packet),
                )
                affected = affected_since(
                    old, state["rounds"][-1], packet, rules, name, visual=visual
                )
                require(files == manifest(packet), "packet moved during impact review")
            if visual:
                require(
                    isinstance(exhibit_review, dict)
                    and set(exhibit_review) == {"actor", "reason", "confirmations"}
                    and all(
                        isinstance(exhibit_review[k], str) and exhibit_review[k].strip()
                        for k in ("actor", "reason")
                    )
                    and exhibit_review["confirmations"]
                    == {item["id"]: item["confirmation"] for item in visual},
                    "protected exhibit changed. Inspect impact and supply a separate exact exhibit review.",
                )
            else:
                require(
                    exhibit_review is None, "no protected exhibit change to confirm"
                )
            context = {
                **config,
                "round_id": round_id,
                "base_revision": base_revision,
                "manifest_sha256": sha(dump(files)),
            }
            meta = {
                "context": context,
                "source": str(packet),
                "manuscript": name,
                "rules": sha(rules),
            }
            if visual:
                meta["exhibit_review"] = exhibit_review
            if current and state.get("technical_decisions"):
                from .graph import delta

                changed = delta(
                    read_json(old / "packet/record.json"),
                    read_json(old / "manifest.json"),
                    record,
                    files,
                )
                meta["changed_plan_refs"] = changed["changed"] + changed["downstream"]
            if from_feedback:
                from .plan import trace_changes

                meta["plan_edits"] = trace_changes(
                    existing, from_feedback, record, files
                )
            dest = inside(rounds, round_id)
            require(
                all(r["context"]["round_id"] != round_id for r in state["rounds"]),
                "round ID already used",
            )
            if dest.exists():
                # A crash after rename but before the ledger save may leave a complete packet.
                require(
                    read_json(dest / "round.json") == meta
                    and manifest(dest / "packet") == files
                    and {p.name for p in dest.iterdir()}
                    == {"round.json", "manifest.json", "packet", "CURRENT.md"}
                    and (dest / "manifest.json").read_bytes() == dump(files)
                    and (dest / "CURRENT.md").read_bytes() == rules,
                    "conflicting round directory",
                )
            else:
                with tempfile.TemporaryDirectory(dir=rounds) as tmp:
                    folder = Path(tmp) / "new"
                    folder.mkdir(mode=0o700)
                    shutil.copytree(packet, folder / "packet", symlinks=True)
                    require(
                        manifest(folder / "packet") == files == manifest(packet),
                        "packet moved during freeze",
                    )
                    atomic(folder / "manifest.json", dump(files))
                    atomic(folder / "round.json", dump(meta))
                    atomic(folder / "CURRENT.md", rules)
                    folder.rename(dest)
            if current and affected:
                state["debt"].append(
                    {
                        "round_id": current,
                        "reason": "Changed inputs require author reconciliation",
                        "intents": affected,
                        "detected_in": round_id,
                    }
                )
            state["rounds"].append(meta)
            atomic(self.path / "ledger.json", dump(state))
            return context

    @contextmanager
    def transaction(self):
        with self._lock() as (config, state):
            require(state["rounds"], "freeze a packet first")
            yield Session(self.path, config, state)


class Session:
    """Public operations take the workspace lock once, including on replay."""

    def __init__(self, workspace, config, state):
        self.workspace = workspace
        self.state = state
        self.meta = state["rounds"][-1]
        self.context = self.meta["context"]
        self.root = inside(workspace, "rounds/" + identifier(self.context["round_id"]))
        self.events = state["events"]
        self.by_id = {}
        rounds = {r["context"]["round_id"]: r["context"] for r in state["rounds"]}
        require(len(rounds) == len(state["rounds"]), "duplicate frozen round ID")
        for ctx in rounds.values():
            require(
                {
                    k: ctx[k]
                    for k in ("project_id", "paper_id", "core_project_id")
                    if k in ctx
                }
                == config,
                "workspace binding changed",
            )
        for e in self.events:
            validate_event(e)
            require(
                e["id"] not in self.by_id and e["round_id"] in rounds,
                "duplicate event or unknown round",
            )
            self._parents(e, rounds[e["round_id"]])
            self.by_id[e["id"]] = e
        self.check_frozen()

    def frozen(self, round_id):
        """Verify the selected ledger snapshot, independent of its old working path."""
        identifier(round_id)
        meta = next(
            (r for r in self.state["rounds"] if r["context"]["round_id"] == round_id),
            None,
        )
        require(meta is not None, "unknown frozen round")
        root = inside(self.workspace, "rounds/" + round_id)
        path = inside(root, "manifest.json")
        require(
            read_json(root / "round.json") == meta
            and sha(path.read_bytes()) == meta["context"]["manifest_sha256"]
            and read_json(path) == manifest(root / "packet")
            and sha(inside(root, "CURRENT.md").read_bytes()) == meta["rules"]
            and source_name(root / "packet") == meta["manuscript"],
            "frozen packet changed; preserve edits and reconcile",
        )
        return root, meta

    def check_frozen(self):
        self.frozen(self.context["round_id"])

    def current(self):
        self.check_frozen()
        require(
            manifest(Path(self.meta["source"]))
            == read_json(self.root / "manifest.json")
            and sha(inside(self.workspace, "CURRENT.md").read_bytes())
            == self.meta["rules"],
            "stale base or rules; inspect impact and freeze a new round",
        )

    def _parents(self, event, context):
        require(
            {
                k: v
                for k, v in event.items()
                if k
                not in (
                    "kind",
                    "producer",
                    "parents",
                    "id",
                    "payload",
                    "schema_version",
                )
            }
            == context,
            "event does not match the frozen round",
        )
        parents = [self.by_id.get(key) for key in event["parents"]]
        require(
            all(p and p["round_id"] == context["round_id"] for p in parents),
            "missing or cross-round parent",
        )
        kinds = [p["kind"] for p in parents]
        kind = event["kind"]
        expected = {
            "request": [],
            "preview": ["admission"],
            "review": ["preview"],
            "delivery": ["disposition"],
        }
        if kind in expected:
            require(kinds == expected[kind], "wrong parent kind")
        elif kind == "admission":
            require(set(kinds) == {"request"}, "admission needs requests")
        else:
            require(
                set(kinds) == {"request"}
                or (
                    kinds.count("preview") == 1 and set(kinds) <= {"preview", "review"}
                ),
                "disposition needs requests or a single preview with its reviews",
            )
            require(
                event["payload"]["outcome"] != "accept" or "preview" in kinds,
                "acceptance needs a preview",
            )
            if "preview" in kinds:
                preview = parents[kinds.index("preview")]
                require(
                    all(
                        p["parents"] == [preview["id"]]
                        for p in parents
                        if p["kind"] == "review"
                    ),
                    "review of a different preview",
                )

    def append(self, event):
        validate_event(event)
        require(
            all(
                d["id"] != event["id"]
                for group in ("technical_decisions", "wording_decisions")
                for d in self.state.get(group, [])
            ),
            "technical decision ID collision",
        )
        old = self.by_id.get(event["id"])
        if old:
            require(dump(old) == dump(event), "event ID collision")
            return old
        self._parents(event, self.context)
        if event["kind"] not in ("request", "delivery"):
            self.current()
        self.events.append(event)
        self.by_id[event["id"]] = event
        atomic(self.workspace / "ledger.json", dump(self.state))
        return event

    def emit(self, kind, id, parents, payload):
        return self.append(
            dict(
                self.context,
                schema_version=VERSION,
                kind=kind,
                producer=PRODUCERS[kind],
                id=id,
                parents=parents,
                payload=payload,
            )
        )

    def save_receipt(self, event_id, receipt):
        return artifact(
            self.root, f"receipts/{identifier(event_id)}.json", dump(receipt)
        )

    def debt(self, reason, affected):
        require(reason.strip() and affected, "describe the bypass and affected intents")
        known = {
            i["intent_id"]
            for i in read_json(self.root / "packet/record.json")["intents"]
        }
        require(
            set(affected) <= known | {"*"},
            "unknown intent in debt record; use * for the whole packet",
        )
        self.state["debt"].append(
            {
                "round_id": self.context["round_id"],
                "reason": reason,
                "intents": affected,
            }
        )
        atomic(self.workspace / "ledger.json", dump(self.state))
        return self.state["debt"][-1]
