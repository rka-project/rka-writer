"""Inventory coverage, version binding, author control and private output."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from rka_writer import workflow
from rka_writer.checks import impact
from rka_writer.inventory import inventory, markdown
from rka_writer.io_utils import dump, manifest, read_json, sha
from rka_writer.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "docs/examples/revision-inventory"


@pytest.fixture
def paper(tmp_path):
    ws = Workspace.create(tmp_path / "workspace", "lab", "ranking")
    shutil.copytree(EXAMPLE / "packet", ws.path / "packet", dirs_exist_ok=True)
    return ws


def freeze(ws, record=None, source=None):
    if record is not None:
        (ws.path / "packet/record.json").write_bytes(dump(record))
    if source is not None:
        (ws.path / "packet/main.md").write_text(source)
    ws.freeze(ws.path / "packet", "original", "local:author")


def cli(ws, *args, code=0):
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "rka_writer",
            "--workspace",
            ws.path,
            "inventory",
            *args,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == code, result.stderr
    if code == 2:
        assert result.stdout == ""
        return result.stderr
    return result.stdout


def test_inventory_reports_setup_and_reuse_without_copying_private_files(paper):
    freeze(paper)
    before = manifest(paper.path)
    doc = json.loads(cli(paper))
    assert doc["context"]["round_id"] == "original" and doc["target"] == "base"
    assert doc["source_sha256"] == before["packet/main.md"]
    first, second = doc["paragraphs"]
    assert first["paragraph_id"] == "metric" and second["owner"] == "fictional author"
    assert second["sentences"][0]["intent"] == "infer@1"
    assert [r["line"] for r in first["sentences"]] == [2, 4]
    deps = doc["dependencies"]
    assert deps["terms"]["metric"]["definition_locations"] == [
        {"intent": "define@1", "paragraph_id": "metric", "line": 2}
    ]
    assert [r["via"] for r in deps["examples"]["coast"]["uses"]] == [
        "example_ids",
        "reuse_example_ids",
    ]
    assert deps["exhibits"]["map"]["sha256"] == before["packet/legend.txt"]
    assert deps["evidence"]["comparison"]["file_status"] == "present"
    assert "Illustrative legend only" not in json.dumps(doc)
    assert "240" not in str(deps["examples"])
    assert "writer-intent:" not in json.dumps(doc)
    assert cli(paper, "--format", "markdown") == markdown(doc)
    assert manifest(paper.path) == before


def test_missing_explanation_is_a_review_item_and_does_not_act_for_author(paper):
    freeze(paper)
    target = EXAMPLE / "cut.md"
    before = manifest(paper.path)
    doc = json.loads(
        cli(paper, "--candidate", target, "--reading-round", "original", code=1)
    )
    assert doc["issues"] == []
    assert [x["code"] for x in doc["review_items"]] == ["definition_not_located"]
    assert doc["reading_comparison"]["reading_to_target"][0]["before"][0]["line"] == 2
    assert doc["source_sha256"] == sha(target.read_bytes())
    assert doc["history"] == [] and manifest(paper.path) == before


def test_setup_and_definition_arrive_after_use(paper):
    lines = (paper.path / "packet/main.md").read_text().splitlines(keepends=True)
    freeze(paper, source="".join(lines[-2:] + lines[:-2]))
    with paper.transaction() as s:
        doc = inventory(s)
    assert [p["paragraph_id"] for p in doc["paragraphs"]] == ["result", "metric"]
    assert {r["code"] for r in doc["review_items"]} == {
        "definition_after_first_use",
        "setup_not_yet_located",
    }
    assert {r["intent"] for r in doc["review_items"]} == {"infer@1"}


def test_manual_file_change_reopens_only_linked_intent_and_preserves_history(paper):
    freeze(paper)
    before = manifest(paper.path / "rounds/original")
    (paper.path / "packet/legend.txt").write_text("Revised legend.")
    with paper.transaction() as s:
        assert workflow.changes(s)["impacted"] == ["setup"]
        with pytest.raises(ValueError, match="stale base"):
            inventory(s)
    paper.freeze(paper.path / "packet", "revised", "local:2", previous="original")
    with paper.transaction() as s:
        updated = inventory(s, reading_round="original")
    assert updated["open_debt"][0]["intents"] == ["setup"]
    files = updated["reading_comparison"]["other_files_since_reading"]
    assert [f["path"] for f in files] == ["legend.txt"]
    assert updated["reading_comparison"]["reading_to_target"] == []
    assert manifest(paper.path / "rounds/original") == before


def test_missing_external_and_invalid_paths_remain_distinguishable(paper):
    rec = read_json(paper.path / "packet/record.json")
    rec["exhibits"]["map"]["path"] = "absent.txt"
    del rec["exhibits"]["counts"]["path"]
    freeze(paper, rec)
    with paper.transaction() as s:
        doc = inventory(s)
    assert doc["dependencies"]["exhibits"]["counts"]["file_status"] == "outside_packet"
    assert doc["dependencies"]["exhibits"]["map"]["file_status"] == "missing"
    assert [x["code"] for x in doc["review_items"]] == ["missing_exhibit"]
    rec["exhibits"]["map"]["path"] = "../outside"
    (paper.path / "packet/record.json").write_bytes(dump(rec))
    paper.freeze(paper.path / "packet", "next", "local:2", previous="original")
    assert "unsafe packet path" in cli(paper, code=2)


def test_literal_alias_outside_a_term_lock_is_advisory_and_scoped(paper):
    source = (
        (paper.path / "packet/main.md")
        .read_text()
        .replace("map covers", "map of radius covers")
    )
    freeze(paper, source=source)
    with paper.transaction() as s:
        doc = inventory(s)
    assert not doc["issues"]
    assert [(r["code"], r["line"]) for r in doc["review_items"]] == [
        ("unlinked_forbidden_form", 4)
    ]


def test_invalid_binding_withholds_an_incomplete_outline(paper):
    rec = read_json(paper.path / "packet/record.json")
    rec["intents"][2]["reuse_example_ids"] = ["unknown"]
    freeze(paper, rec)
    doc = json.loads(cli(paper, code=1))
    assert doc["issues"][0]["code"] == "missing_dependency"
    assert not doc["paragraphs"] and not doc["dependencies"]
    assert "outline is withheld" in markdown(doc)


def test_changed_example_affects_use_as_well_as_setup(paper):
    a = read_json(paper.path / "packet/record.json")
    b = read_json(paper.path / "packet/record.json")
    b["examples"]["coast"]["parameters"]["area"]["value"] = "inland districts"
    assert impact(a, b) == ["infer", "setup"]
    a["intents"][1]["reuse_example_ids"] = ["coast"]
    freeze(paper, a)
    assert "example_role" in {
        x["code"] for x in json.loads(cli(paper, code=1))["issues"]
    }


def test_inventory_markdown_escapes_untrusted_text_and_preserves_actual_prose(paper):
    rec = read_json(paper.path / "packet/record.json")
    rec["owner"] = "<img src=x>\n# Not a heading"
    rec["intents"][0]["text"] = "[Open](https://invalid.test)"
    freeze(paper, rec)
    rendered = cli(paper, "--format", "markdown")
    assert (
        "<img" not in rendered
        and "\n# Not" not in rendered
        and "[Open](" not in rendered
    )
    assert "We rank plans by reach (i.e., the share of districts served)." in rendered
    assert "Study area" in rendered and "Rows A and B" in rendered


def test_inventory_reports_context_and_nonblocking_reading_questions(paper, tmp_path):
    r = read_json(paper.path / "packet/record.json")
    r["claims"] = {"k": {"statement": "A pilot includes a counting step."}}
    r["intents"] = [
        {
            "intent_id": "x",
            "paragraph_id": "p",
            "version": 1,
            "text": "Identify the next step.",
            "context_claim_ids": ["k"],
        }
    ]
    r["paragraphs"] = {"p": {"purpose": "Describe a pilot.", "owner": "Researcher"}}
    r["locked_spans"] = []
    source = "<!-- writer-intent: x@1 | Identify the next step. -->\nThe team plans another pilot.\n"
    freeze(paper, r, source)
    candidate = tmp_path / "variant.md"
    candidate.write_text(source.replace("plans", "completed"))
    with paper.transaction() as s:
        view = inventory(s, candidate)
    assert not view["issues"]
    assert view["dependencies"]["claims"]["k"]["uses"][0]["via"] == "context_claim_ids"
    assert any(item["code"] == "work_status" for item in view["review_items"])
    assert "A pilot includes a counting step." in markdown(view)
