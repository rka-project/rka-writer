"""Run locally from the Writer checkout with python -m rka_writer."""

import argparse
import os
import sys
from pathlib import Path

from . import workflow
from .io_utils import dump, read_json
from .workspace import Workspace


def parser():
    cli = argparse.ArgumentParser(prog="python -m rka_writer", description=__doc__)
    cli.add_argument(
        "--workspace",
        type=Path,
        required=True,
        help="Private paper directory outside Git",
    )
    cmds = cli.add_subparsers(dest="cmd", required=True)
    init = cmds.add_parser("init", help="Create an empty private workspace")
    init.add_argument("--project", required=True)
    init.add_argument("--paper", required=True)
    freeze = cmds.add_parser("freeze", help="Freeze one selected input packet")
    freeze.add_argument("--packet", type=Path)
    freeze.add_argument("--round", required=True)
    freeze.add_argument("--base", required=True)
    freeze.add_argument("--previous", help="Required for every subsequent round")
    check = cmds.add_parser(
        "check", help="Check a base, local revision, or replayed Suite preview"
    )
    compare = check.add_mutually_exclusive_group()
    compare.add_argument("--candidate", type=Path)
    compare.add_argument("--preview")
    cmds.add_parser(
        "impact", help="Inspect manual edits, rule changes and upstream changes"
    )
    cmds.add_parser("status", help="Read the latest round, events and debt")
    debt = cmds.add_parser("debt", help="Record a time-pressure bypass")
    reconcile = cmds.add_parser(
        "reconcile", help="Record author reconciliation after freezing a new base"
    )
    for p in (debt, reconcile):
        p.add_argument("--reason", required=True)
        p.add_argument("--intents", nargs="+", required=True)
    reconcile.add_argument("--actor", required=True)
    admit = cmds.add_parser(
        "admit", help="Bind approved meanings to current request events"
    )
    admit.add_argument("--requests", nargs="+", required=True)
    admit.add_argument("--intents", nargs="+", required=True)
    admit.add_argument(
        "--unrelated",
        type=Path,
        help="JSON map of independent C/D event IDs to reasons",
    )
    preview = cmds.add_parser("preview", help="Replay a supplied Suite v1 plan locally")
    preview.add_argument("--admission", required=True)
    supplied = preview.add_mutually_exclusive_group(required=True)
    supplied.add_argument("--plan", type=Path)
    supplied.add_argument(
        "--replacements",
        type=Path,
        help="JSON map from admitted intent ID to supplied wording",
    )
    reader = cmds.add_parser(
        "reader", help="Index the visible text only, without inference"
    )
    review = cmds.add_parser("review", help="Import a scoped independent report")
    scope = cmds.add_parser("scope", help="Show exact scope for an author decision")
    target = scope.add_mutually_exclusive_group(required=True)
    target.add_argument("--preview")
    target.add_argument("--requests", nargs="+")
    scope.add_argument(
        "--form",
        type=Path,
        help="Also save a blank, scope-bound author form to a new file",
    )
    decide = cmds.add_parser("decide", help="Record one explicit author decision")
    for p in (admit, preview, review, decide):
        p.add_argument("--id", required=True)
    for p in (review, decide):
        p.add_argument("--input", type=Path, required=True)
    for p in (reader, review):
        p.add_argument("--preview", required=True)
        p.add_argument(
            "--reviewer", type=Path, required=True, help="Trusted Reviewer checkout"
        )
    for p in (preview, check, reader, review, scope, decide):
        p.add_argument(
            "--suite",
            type=Path,
            default=Path(__file__).resolve().parents[2] / "fu-research-suite",
            help="Trusted Fu Suite checkout (defaults to sibling)",
        )
    return cli


def run(a):
    if a.cmd == "init":
        Workspace.create(a.workspace, a.project, a.paper)
        return {
            "workspace": str(a.workspace),
            "next": "Prepare the selected packet and freeze it.",
        }
    ws = Workspace(a.workspace)
    if a.cmd == "freeze":
        return ws.freeze(
            a.packet or ws.path / "packet", a.round, a.base, previous=a.previous
        )
    with ws.transaction() as s:
        if a.cmd == "status":
            return {
                "context": s.context,
                "events": [(e["id"], e["kind"]) for e in s.events],
                "debt": s.state["debt"],
                "impact": workflow.changes(s),
            }
        if a.cmd == "check":
            if a.preview:
                return workflow.inspect_candidate(s, a.preview, a.suite)
            if not a.candidate:
                s.current()
            return workflow.check(s, a.candidate)
        if a.cmd == "impact":
            return workflow.changes(s)
        if a.cmd == "debt":
            return s.debt(a.reason, a.intents)
        if a.cmd == "reconcile":
            return workflow.reconcile(s, a.actor, a.reason, a.intents)
        if a.cmd == "admit":
            return workflow.admission(
                s,
                a.id,
                a.requests,
                a.intents,
                read_json(a.unrelated) if a.unrelated else {},
            )
        if a.cmd == "preview":
            plan = (
                read_json(a.plan)
                if a.plan
                else workflow.native_plan(
                    s,
                    workflow.here(s, a.admission, "admission"),
                    read_json(a.replacements),
                )
            )
            return workflow.preview(s, a.id, a.admission, plan, a.suite)
        if a.cmd == "reader":
            return workflow.export_reader(s, a.preview, a.suite, a.reviewer)
        if a.cmd == "review":
            return workflow.review(
                s, a.id, a.preview, read_json(a.input), a.suite, a.reviewer
            )
        if a.cmd == "scope":
            view = workflow.decision_scope(s, a.requests, a.preview, a.suite)
            if a.form:
                from .io_utils import require

                target = a.form.resolve()
                require(
                    not target.is_relative_to(s.workspace.resolve() / "rounds")
                    and not target.is_relative_to(Path(s.meta["source"]).resolve()),
                    "keep author inputs outside frozen and working packets",
                )
                with a.form.open("xb") as output:
                    output.write(dump(workflow.decision_form(view)))
            return view
        if a.cmd == "decide":
            return workflow.decide(s, a.id, read_json(a.input), a.suite)


def main():
    os.umask(0o077)
    a = parser().parse_args()
    try:
        result = run(a)
        sys.stdout.buffer.write(dump(result))
        return int(
            a.cmd in ("check", "impact")
            and bool(
                result.get("issues")
                or result.get("raw_blocking")
                or result.get("needs_reconciliation")
            )
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
    ) as exc:
        print(f"Writer stopped: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
