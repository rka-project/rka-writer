"""Run locally from the Writer checkout with python -m rka_writer."""

import argparse
import os
import sys
from pathlib import Path

from . import workflow
from .io_utils import dump, read_json, require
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
    init.add_argument(
        "--question", help="Start an exploratory plan before any manuscript exists"
    )
    init.add_argument(
        "--audience", default="", help="Intended readers for this question"
    )
    freeze = cmds.add_parser("freeze", help="Freeze one selected input packet")
    freeze.add_argument("--packet", type=Path)
    freeze.add_argument("--round", required=True)
    freeze.add_argument("--base", required=True)
    freeze.add_argument("--previous", help="Required for every subsequent round")
    freeze.add_argument(
        "--from-feedback",
        nargs="+",
        help="Link an upstream edit to open, routed Desk event IDs",
    )
    freeze.add_argument(
        "--exhibit-review",
        type=Path,
        help="Author review of exact protected exhibit changes from impact",
    )
    overview = cmds.add_parser(
        "map", help="Inspect the current argument, feedback and affected work"
    )
    overview.add_argument("--format", choices=("json", "html"), default="json")
    overview.add_argument(
        "--working",
        action="store_true",
        help="Preview the unfrozen plan, including an initial exploration",
    )
    overview.add_argument(
        "--since", help="Compare to this frozen round in the same workspace"
    )
    technical = cmds.add_parser(
        "technical", help="Review one exact technical bundle or record its decision"
    )
    targets = technical.add_mutually_exclusive_group(required=True)
    targets.add_argument("--intents", nargs="+", metavar="ID@VERSION")
    targets.add_argument(
        "--targets",
        nargs="+",
        metavar="REF",
        help="Select exact graph items such as claim:rank before drafting",
    )
    technical_action = technical.add_mutually_exclusive_group()
    technical_action.add_argument(
        "--decision",
        type=Path,
        help="Previously reviewed scope, actor, reason and outcome",
    )
    technical_action.add_argument(
        "--form",
        type=Path,
        help="Create a blank technical decision bound to this preview",
    )
    brief = cmds.add_parser(
        "brief", help="Prepare one intent in reader context without drafting"
    )
    brief.add_argument("--intent", required=True, metavar="ID@VERSION")
    sentence = cmds.add_parser(
        "sentence", help="Review or select one supplied planning sentence"
    )
    sentence.add_argument("--intent", required=True, metavar="ID@VERSION")
    sentence.add_argument(
        "--input", type=Path, required=True, help="UTF-8 text, one sentence"
    )
    wording = sentence.add_mutually_exclusive_group()
    wording.add_argument(
        "--decision",
        type=Path,
        help="Author, reason, meaning check and exact reviewed scope",
    )
    wording.add_argument(
        "--form",
        type=Path,
        help="Create a blank wording decision bound to this preview",
    )
    assemble = cmds.add_parser(
        "assemble", help="Print a complete local candidate from selected sentences"
    )
    assemble.add_argument("--format", choices=("json", "markdown"), default="json")
    assemble.add_argument(
        "--section", help="Assemble one ready section in outline order"
    )
    route = cmds.add_parser(
        "route", help="Link a Desk request to a current planning decision"
    )
    route.add_argument("--event", required=True)
    route.add_argument(
        "--layer",
        choices=("science", "structure", "expression", "no_change"),
        required=True,
    )
    route.add_argument("--targets", nargs="+", required=True)
    route.add_argument("--reason", required=True)
    route.add_argument("--proposal")
    check = cmds.add_parser(
        "check", help="Check a base, local revision, or replayed Suite preview"
    )
    inventory = cmds.add_parser(
        "inventory", help="Trace a checked passage, examples and dependencies privately"
    )
    inventory.add_argument("--format", choices=("json", "markdown"), default="json")
    for command in (check, inventory):
        compare = command.add_mutually_exclusive_group()
        compare.add_argument("--candidate", type=Path)
        compare.add_argument("--preview")
        command.add_argument(
            "--reading-round",
            metavar="ID",
            help="Also compare visible sentences to this frozen base for private review",
        )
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
    for p in (preview, check, inventory, reader, review, scope, decide):
        p.add_argument(
            "--suite",
            type=Path,
            default=Path(__file__).resolve().parents[2] / "fu-research-suite",
            help="Trusted Fu Suite checkout (defaults to sibling)",
        )
    return cli


def _form(s, path, fields):
    target = path.resolve()
    require(
        not target.is_relative_to(s.workspace.resolve() / "rounds")
        and not target.is_relative_to(Path(s.meta["source"]).resolve()),
        "keep author inputs outside frozen and working packets",
    )
    with path.open("xb") as output:
        output.write(dump(fields))


def _blank(s, path, view, **fields):
    if path:
        _form(
            s,
            path,
            {
                "decision_id": "",
                "actor": "",
                "reason": "",
                "expected": view["scope_sha256"],
                **fields,
            },
        )
    return view


def run(a):
    if a.cmd == "init":
        Workspace.create(
            a.workspace, a.project, a.paper, question=a.question, audience=a.audience
        )
        return {
            "workspace": str(a.workspace),
            "next": "Explore the provisional plan with map --working."
            if a.question
            else "Prepare the selected packet and freeze it.",
        }
    ws = Workspace(a.workspace)
    if a.cmd == "map" and a.working:
        from .plan import working

        return working(ws, since=a.since)
    if a.cmd == "freeze":
        return ws.freeze(
            a.packet or ws.path / "packet",
            a.round,
            a.base,
            previous=a.previous,
            from_feedback=a.from_feedback,
            exhibit_review=read_json(a.exhibit_review) if a.exhibit_review else None,
        )
    with ws.transaction() as s:
        if a.cmd in ("sentence", "assemble"):
            from . import draft

            if a.cmd == "assemble":
                return draft.assemble(s, section=a.section)
            text = a.input.read_text(encoding="utf-8").removesuffix("\n")
            if a.decision is None:
                return _blank(
                    s, a.form, draft.proposal(s, a.intent, text), meaning_checked=False
                )
            return draft.select(s, a.intent, text, **read_json(a.decision))
        if a.cmd in ("map", "technical", "brief", "route"):
            from . import plan

            if a.cmd == "map":
                return plan.overview(s, since=a.since)
            if a.cmd == "route":
                return plan.route(s, a.event, a.layer, a.targets, a.reason, a.proposal)
            if a.cmd == "brief":
                return plan.brief(s, a.intent)
            refs = a.targets or a.intents
            if a.decision is None:
                return _blank(
                    s,
                    a.form,
                    plan.scope(s, refs, targets=bool(a.targets)),
                    outcome=None,
                )
            return plan.decide(
                s, refs=refs, targets=bool(a.targets), **read_json(a.decision)
            )
        if a.cmd == "status":
            return {
                "context": s.context,
                "events": [(e["id"], e["kind"]) for e in s.events],
                "debt": s.state["debt"],
                "impact": workflow.changes(s),
            }
        if a.cmd == "inventory":
            from .inventory import inventory

            return inventory(s, a.candidate, a.preview, a.suite, a.reading_round)
        if a.cmd == "check":
            if a.preview:
                return workflow.inspect_candidate(
                    s, a.preview, a.suite, reading_round=a.reading_round
                )
            if not a.candidate:
                s.current()
            return workflow.check(s, a.candidate, reading_round=a.reading_round)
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
                _form(s, a.form, workflow.decision_form(view))
            return view
        if a.cmd == "decide":
            return workflow.decide(s, a.id, read_json(a.input), a.suite)


def main():
    os.umask(0o077)
    a = parser().parse_args()
    try:
        result = run(a)
        if a.cmd == "map" and a.format == "html":
            from .map_view import render

            sys.stdout.buffer.write(render(result).encode())
        elif a.cmd == "assemble" and a.format == "markdown":
            sys.stdout.buffer.write(result["source"].encode())
        elif a.cmd == "inventory" and a.format == "markdown":
            from .inventory import markdown

            sys.stdout.buffer.write(markdown(result).encode())
        else:
            sys.stdout.buffer.write(dump(result))
        return int(
            a.cmd in ("check", "impact", "inventory")
            and bool(
                result.get("issues")
                or result.get("review_items")
                or result.get("raw_blocking")
                or result.get("needs_reconciliation")
                or result.get("reading_comparison", {}).get("unavailable")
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
