"""Exercise the planning and feedback loop, only on the fictional library study."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "docs/examples/argument-map"
CHOICES = {
    "define@1": "We measure reach by the share of districts served.",
    "compare@1": "In the pilot, Route A served more districts but fewer people than Route B.",
    "explain@1": "A district counts once in this ranking, however many people use the service there.",
    "deduplicate@1": "The team checks the log for repeat entries before counting visits.",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desk", type=Path, default=ROOT.parent / "proposal-desk")
    parser.add_argument(
        "--workspace",
        type=Path,
        help="A new directory outside Git for the fictional paper",
    )
    args = parser.parse_args()
    desk = args.desk.resolve() / "desk.py"
    if not desk.is_file():
        parser.error("Supply the trusted Proposal Desk checkout.")
    os.umask(0o077)
    ws = (
        args.workspace or Path(tempfile.mkdtemp(prefix="argument-")) / "study"
    ).absolute()
    if ws.exists():
        parser.error("Use a new private path.")
    print("Fictional workspace", ws, flush=True)

    def run(*args, mode="json"):
        result = subprocess.run(
            [sys.executable, "-B", *args],
            capture_output=True,
            check=False,
            text=True,
            cwd=ROOT,
            timeout=45,
        )
        if mode == "impact" and result.returncode == 1:
            return json.loads(result.stdout)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout if mode == "text" else json.loads(result.stdout)

    def writer(*args, **kw):
        return run("-m", "rka_writer", "--workspace", ws, *args, **kw)

    def request(file, key):
        run(
            desk,
            "request",
            "--workspace",
            ws,
            "--writer-root",
            ROOT,
            "--id",
            key,
            "--input",
            EXAMPLE / file,
        )

    writer("init", "--project", "demo", "--paper", "library-routes")
    packet = ws / "packet"
    shutil.copytree(EXAMPLE / "packet", packet, dirs_exist_ok=True)
    # Use the shape of the public scoped reads. No installed Core is needed.
    shutil.copytree(EXAMPLE / "core", packet / "core")
    record = packet / "record.json"
    data = json.loads(record.read_bytes())
    data["plan"]["source_project_id"] = "prj_demo_library"
    data["evidence"]["journal"] = {
        "label": "Original record of the pilot week",
        "source_id": "jrn_demo_districts",
        "path": "core/journal.json",
        "locator": "Log entry, routes A and B",
        "scope": "One week.",
        "snapshot": {"kind": "journal"},
    }
    data["evidence"]["observation"] = {
        "label": "Core observation with a reviewed scope",
        "source_id": "clm_demo_comparison",
        "path": "core/scoped.json",
        "locator": "Pilot observation, scope revision 1",
        "scope": "The two routes in the pilot week.",
        "snapshot": {"kind": "claim", "journal": "journal", "scope_revision": 1},
    }
    data["plan"]["claim_sources"]["rank"].append("observation")
    record.write_text(json.dumps(data, indent=2) + "\n")
    visual = (packet / "routes.svg").read_bytes()
    explore = writer("map", "--working")
    assert explore["working"] and not list((ws / "rounds").iterdir())
    writer("freeze", "--round", "pilot", "--base", "local:pilot")
    form = ws / "example-input.json"
    author = "Fictional author"

    def technical(refs, key, reason):
        view = writer("technical", "--intents", *refs)
        assert not view["blockers"]
        form.write_text(
            json.dumps(
                {
                    "actor": author,
                    "reason": reason,
                    "decision_id": key,
                    "outcome": "freeze",
                    "expected": view["scope_sha256"],
                }
            )
        )
        writer("technical", "--intents", *refs, "--decision", form)

    def sentence(name, words, key):
        writer("brief", "--intent", name)
        text = ws / "sentence.txt"
        text.write_text(words)
        cmd = ("sentence", "--intent", name, "--input", text)
        view = writer(*cmd)
        form.write_text(
            json.dumps(
                {
                    "actor": author,
                    "reason": "Checked this fictional example and the reader's question.",
                    "decision_id": key,
                    "expected": view["scope_sha256"],
                    "meaning_checked": True,
                }
            )
        )
        writer(*cmd, "--decision", form)

    technical(
        list(CHOICES),
        "scope-pilot",
        "The district ranking and the separate log check have local support.",
    )
    for name, words in CHOICES.items():
        sentence(name, words, "choose-" + name)
    initial = writer("assemble")
    before = writer("map")
    assert initial["source"].count("writer-intent:") == 4
    request("structure.json", "reader-order")
    writer(
        "route",
        "--event",
        "reader-order",
        "--layer",
        "structure",
        "--targets",
        "paragraph:comparison",
        "--reason",
        "The reader needs the comparison earlier. The definition still belongs first.",
        "--proposal",
        "Open the comparison with which route ranks higher.",
    )
    # An operator changes one paragraph purpose. Desk stays responsible for closure.
    data["paragraphs"]["comparison"]["purpose"] = (
        "Lead with the route that ranks higher, then explain why."
    )
    record.write_text(json.dumps(data, indent=2) + "\n")
    impact = writer("impact", mode="impact")
    assert (
        impact["impacted"] == ["compare", "explain"] and not impact["protected_changes"]
    )
    writer(
        "freeze",
        "--round",
        "discussion",
        "--base",
        "local:planning-edit",
        "--previous",
        "pilot",
        "--from-feedback",
        "reader-order",
    )
    request("request.json", "population")
    writer(
        "route",
        "--event",
        "population",
        "--layer",
        "science",
        "--targets",
        "claim:rank",
        "--reason",
        "Changing which districts count could change the ranking.",
        "--proposal",
        "Check the denominator and the original counts before changing the claim.",
    )
    view = writer("map", "--since", "pilot")
    assert view["nodes"]["intent:deduplicate@1"]["wording"]["current"]
    assert not view["nodes"]["intent:compare@1"]["wording"]["current"]
    assert not view["nodes"]["intent:define@1"]["wording"]["current"]
    assert view["plan_edits"][0]["event_id"] == "reader-order"
    assert writer("brief", "--intent", "deduplicate@1")["decision_id"] == "scope-pilot"
    assert (packet / "routes.svg").read_bytes() == visual
    assert "Argument map" in writer(
        "map", "--format", "html", "--since", "pilot", mode="text"
    )
    print(
        "One revised contract, two dependent intents, one additional scope question. The log check and figure are unchanged."
    )
    # The snapshot preserves the open discussion. Only the fictional author
    # below closes requests and selects wording on the revised plan.
    clarification = json.loads((EXAMPLE / "structure.json").read_bytes())
    clarification.update(
        event="clarified",
        previous="reader-order",
        summary="Lead with the winning route in the comparison, keeping the definition first.",
        sources=[{"channel": "meeting", "locator": "Fictional discussion, item C"}],
    )
    form.write_text(json.dumps(clarification))
    request(form, "current-order")
    writer(
        "route",
        "--event",
        "current-order",
        "--layer",
        "structure",
        "--targets",
        "paragraph:comparison",
        "--reason",
        "The revised contract already addresses the question.",
    )

    def resolve(event, outcome, reason):
        selection = writer("scope", "--requests", event)["scope"]
        selection.update(
            id="decide-" + event, outcome=outcome, reason=reason, finding_actions=[]
        )
        form.write_text(json.dumps({"actor": author, "decisions": [selection]}))
        writer("decide", "--id", "ruling-" + event, "--input", form)
        run(
            desk,
            "resolve",
            "--workspace",
            ws,
            "--writer-root",
            ROOT,
            "--id",
            "closed-" + event,
            "--previous",
            event,
            "--disposition",
            "ruling-" + event,
        )

    resolve(
        "population",
        "reject",
        "Keep every district in the denominator. The pilot has no library-status breakdown.",
    )
    resolve(
        "current-order",
        "no_change",
        "The updated paragraph contract already leads with the route ranking.",
    )
    writer(
        "reconcile",
        "--actor",
        author,
        "--reason",
        "Reviewed only the two intents under the revised contract.",
        "--intents",
        "compare",
        "explain",
    )
    technical(
        ["compare@1", "explain@1"],
        "scope-local",
        "Start with the geographic ranking and explain how the counts differ.",
    )
    sentence(
        "compare@1",
        "Route A ranked higher by reach in the pilot, even though Route B served more people.",
        "revise-compare",
    )
    sentence("explain@1", CHOICES["explain@1"], "keep-explanation")
    final = writer("assemble")
    assert all(
        final["selections"][k] == initial["selections"][k]
        for k in ("intent:define@1", "intent:deduplicate@1")
    )
    assert (
        len(
            [
                1
                for a, b in zip(
                    initial["source"].splitlines(),
                    final["source"].splitlines(),
                    strict=True,
                )
                if a != b
            ]
        )
        == 1
    )
    assert (
        not writer("map")["feedback"] and (packet / "routes.svg").read_bytes() == visual
    )
    assert not (packet / "main.md").exists()
    after = writer("map", "--since", "pilot")
    edits = after["changes"]["wording"]["edits"]
    assert [edit["ref"] for edit in edits] == ["intent:compare@1"]
    assert len(after["changes"]["wording"]["identical"]) == 3
    assert not after["changes"]["wording"]["under_review"]
    assert not after["changes"]["protected_changes"]
    sys.path.insert(0, str(ROOT))
    from rka_writer.map_view import render

    report = ws / "argument-map.html"
    report.write_text(
        render(view, walkthrough={"explore": explore, "before": before, "after": after})
    )
    print("One sentence changed. Three sentences and the diagram stayed identical.")
    print("Interactive private snapshot", report, flush=True)


if __name__ == "__main__":
    main()
