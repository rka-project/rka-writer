"""Exercise both local CLIs on *only* the bundled fictional material."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WRITER = Path(__file__).resolve().parents[1]
EXAMPLE = WRITER / "docs/contracts/revision-handoff-v1/example"


def load(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desk", type=Path, default=WRITER.parent / "proposal-desk")
    parser.add_argument(
        "--suite", type=Path, default=WRITER.parent / "fu-research-suite"
    )
    parser.add_argument("--reviewer", type=Path, required=True)
    parser.add_argument(
        "--workspace",
        type=Path,
        help="New private directory. A temporary one is created if omitted.",
    )
    args = parser.parse_args()
    os.umask(0o077)
    workspace = (
        args.workspace or Path(tempfile.mkdtemp(prefix="writer-demo-")) / "paper"
    ).absolute()
    if workspace.exists():
        parser.error("choose a new directory for this fictional exercise")
    desk = args.desk.resolve() / "desk.py"
    suite = str(args.suite.resolve())
    reviewer = str(args.reviewer.resolve())
    for path in (
        desk,
        desk.with_name("managed.py"),
        Path(suite) / "fu-research-suite",
        Path(reviewer) / "skills/review-academic-writing",
    ):
        if not path.exists():
            parser.error(f"missing trusted checkout or file: {path}")
    print(f"Fictional workspace: {workspace}", flush=True)

    def invoke(*command, failure=None, plain=False):
        result = subprocess.run(
            [sys.executable, "-B", *command],
            cwd=WRITER,
            text=True,
            capture_output=True,
            check=False,
            timeout=90,
        )
        if failure:
            if not result.returncode or failure.lower() not in result.stderr.lower():
                raise RuntimeError(f"Expected refusal ({failure}): {result.stderr}")
            return
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout if plain else json.loads(result.stdout)

    def writer(*command, **options):
        return invoke("-m", "rka_writer", "--workspace", workspace, *command, **options)

    def client(command, *fields, **options):
        return invoke(
            desk,
            command,
            "--writer-root",
            WRITER,
            "--workspace",
            workspace,
            *fields,
            **options,
        )

    def save(name, data):
        path = workspace / (name + ".json")
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return path

    def submit(name, payload, **options):
        return client(
            "request", "--id", name, "--input", save(name, payload), **options
        )

    def author(name, scope, outcome, reason, actions):
        d = dict(
            scope,
            id="author-" + name,
            outcome=outcome,
            reason=reason,
            meaning_checked=True,
            finding_actions=actions,
        )
        doc = {"actor": "fictional-author", "example_only": True, "decisions": [d]}
        return writer(
            "decide",
            "--id",
            name,
            "--input",
            save("input-" + name, doc),
            "--suite",
            suite,
        )

    writer("init", "--project", "lab-fiction", "--paper", "paper-1")
    packet = workspace / "packet"
    shutil.copytree(EXAMPLE / "packet", packet, dirs_exist_ok=True)
    context = writer("freeze", "--round", "round-7", "--base", "local:07")
    writer("check")
    flow = load(EXAMPLE / "revision-events.json")
    short = load(EXAMPLE / "no-change-events.json")
    submit("req-1", flow[0]["payload"])
    submit("req-1", flow[0]["payload"])
    if len(client("status")["requests"]) != 1:
        raise RuntimeError("duplicate request was not recognized")
    submit("req-2", short[0]["payload"])
    scope = writer("scope", "--requests", "req-2")["scope"]
    author(
        "disp-2", scope, "no_change", "The original already describes planned work.", []
    )
    submit("req-3", short[2]["payload"])
    reopened = dict(
        short[0]["payload"],
        event="reopened",
        previous="req-3",
        reason="A new question about wording.",
        sources=[{"channel": "mail", "locator": "test:message-3"}],
    )
    submit("req-4", reopened)
    invalid = dict(
        reopened, event="resolved", previous="req-4", resolution_ref="disp-2"
    )
    submit("old-resolution", invalid, failure="predates")
    print(
        "Merged two sources, replayed one request, closed without editing and refused a stale resolution."
    )
    writer(
        "admit", "--id", "admit-1", "--requests", "req-1", "--intents", "comparison-1"
    )
    replacement = load(EXAMPLE / "revision.json")["targets"][0]["edits"][0]["new"]
    writer(
        "preview",
        "--id",
        "preview-1",
        "--admission",
        "admit-1",
        "--replacements",
        save("wording", {"comparison-1": replacement}),
        "--suite",
        suite,
    )
    flags = ["--preview", "preview-1", "--suite", suite]
    writer("check", *flags)
    info = writer("reader", *flags, "--reviewer", reviewer)
    folder = workspace / "rounds" / context["round_id"]
    for filename, expected in [
        ("blind/reader.txt", "reader.txt"),
        ("preview/candidate/main.tex", "candidate/main.tex"),
        ("preview/changes.diff", "changes.diff"),
        ("manifest.json", "manifest.json"),
    ]:
        if (folder / filename).read_bytes() != (EXAMPLE / expected).read_bytes():
            raise RuntimeError(f"different output: {filename}")
    print((folder / "preview/changes.diff").read_text())
    # Supplied test observation. No human or model performed this review.
    report = dict(
        flow[3]["payload"], **info, reader="fictional-reader", example_only=True
    )
    del report["report"]
    writer(
        "review",
        *flags,
        "--id",
        "review-1",
        "--reviewer",
        reviewer,
        "--input",
        save("observation", report),
    )
    scope = writer("scope", *flags)["scope"]
    author(
        "disp-1",
        scope,
        "accept",
        "Keep the one-lab limit.",
        flow[4]["payload"]["finding_actions"],
    )
    submit(
        "req-5",
        dict(
            flow[0]["payload"],
            event="resolved",
            previous="req-1",
            resolution_ref="disp-1",
            reason="Accepted by the fictional author.",
        ),
    )
    pending = dict(flow[5]["payload"], content_sha256=info["candidate_sha256"])
    client(
        "delivery",
        "--id",
        "delivery-1",
        "--disposition",
        "disp-1",
        "--input",
        save("pending", pending),
    )
    print(client("handoff", plain=True))
    if (packet / "main.tex").read_bytes() != (EXAMPLE / "packet/main.tex").read_bytes():
        raise RuntimeError("original changed")
    print("Candidate accepted in the simulation. No message sent or document updated.")


if __name__ == "__main__":
    main()
