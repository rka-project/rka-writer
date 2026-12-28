"""A reading comparison is private editorial evidence, never a disposition."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from rka_writer import workflow
from rka_writer.checks import check_document
from rka_writer.io_utils import dump, manifest, read_json, sha
from rka_writer.workspace import Workspace

LONG = "We rank plans by reach (i.e., the share of districts served)."
SHORT = "We rank plans by reach."
USE = "A plan serving fewer residents can therefore rank higher."


def sentence(key, text, version=1):
    return f"<!-- writer-intent: {key}@{version} | private note -->\n{text}\n"


def passage(first):
    return sentence("rank", first) + sentence("contrast", USE)


@pytest.mark.parametrize(
    "text",
    [
        "Use a local record (e.g. the instrument log).",
        "We measure reach (i.e. the share of districts served).",
        "We measure reach (i.e., the share of districts served).",
        "Check the record (e.g. a log) and its author (i.e. the custodian).",
    ],
)
def test_parenthetical_explanation_is_one_sentence_with_original_offsets(text):
    source = sentence("rank", text)
    record = {
        "paragraph_id": "p",
        "purpose": "Explain.",
        "owner": "author",
        "intents": [{"intent_id": "rank", "version": 1, "text": "Explain."}],
    }
    checked = check_document(source, record, filename="main.md")
    assert not checked["issues"] and checked["reader_text"] == text + "\n"
    row = checked["sentences"][0]
    assert source.encode()[row["start"] : row["end"]] == text.encode()
    for two in (text + " Another sentence.", "A record (e.g. the log. Check again)."):
        failed = check_document(sentence("rank", two), record, filename="main.md")
        assert [i["code"] for i in failed["issues"]] == ["sentence_count"]


def freeze(ws, name, previous, source, **updates):
    packet = ws.path / "packet"
    record = {
        "paragraph_id": "plans",
        "purpose": "Explain why the rankings differ.",
        "owner": "author",
        "intents": [
            {"intent_id": "rank", "version": 1, "text": "Introduce the metric."},
            {"intent_id": "contrast", "version": 1, "text": "Explain the difference."},
        ],
        **updates,
    }
    (packet / "record.json").write_bytes(dump(record))
    (packet / record.get("manuscript", "main.md")).write_bytes(source.encode())
    return ws.freeze(packet, name, "local:" + name, previous=previous)


@pytest.fixture
def paper(tmp_path):
    ws = Workspace.create(tmp_path / "paper", "lab", "study")
    freeze(ws, "original", None, passage(LONG))
    freeze(ws, "short", "original", passage(SHORT))
    return ws


def cli(ws, *options, code=0):
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "rka_writer",
            "--workspace",
            ws.path,
            "check",
            *options,
        ],
        cwd=Path(__file__).resolve().parents[1],
        check=False,
        capture_output=True,
        timeout=30,
    )
    assert run.returncode == code, run.stderr
    if code == 2:
        assert not run.stdout
        return run.stderr.decode()
    return json.loads(run.stdout)


def test_cumulative_loss_is_visible_even_without_an_adjacent_change(paper, tmp_path):
    target = tmp_path / "candidate.md"
    target.write_bytes(passage(SHORT).replace("\n", "\r\n").encode())
    before = manifest(paper.path)
    ordinary = cli(paper, "--candidate", target)
    assert "reading_comparison" not in ordinary
    result = cli(paper, "--candidate", target, "--reading-round", "original")
    report = result.pop("reading_comparison")
    assert result == ordinary and not result["issues"]
    assert report["target_source_sha256"] == sha(target.read_bytes())
    assert report["base"]["source_sha256"] == sha(passage(SHORT).encode())
    assert report["reading"]["source_sha256"] == sha(passage(LONG).encode())
    assert report["reading"]["base_revision"] == "local:original"
    assert report["base_to_target"] == []
    (change,) = report["reading_to_target"]
    assert change["before"][0]["visible"] == LONG
    assert change["after"][0]["visible"] == SHORT
    assert change["next_sentence"]["visible"] == USE
    assert change["next_sentence"]["line"] == 4
    assert report["record_impact_since_reading"] == []
    assert "private note" not in json.dumps(report)
    assert LONG not in ordinary["reader_text"]
    assert manifest(paper.path) == before


def test_repair_can_restore_the_reading_version(paper, tmp_path):
    candidate = tmp_path / "repair.md"
    candidate.write_text(passage(LONG))
    with paper.transaction() as s:
        result = workflow.check(s, candidate, reading_round="original")
    report = result["reading_comparison"]
    assert report["reading_to_target"] == []
    assert report["base_to_target"][0]["after"][0]["visible"] == LONG
    assert result["impacted"] == ["rank"]


def test_compare_frozen_bases_with_different_records_and_sentence_order(paper):
    freeze(
        paper,
        "new",
        "short",
        sentence("contrast", USE) + sentence("rank", LONG, 2),
        intents=[
            {"intent_id": "contrast", "version": 1, "text": "Explain the difference."},
            {"intent_id": "rank", "version": 2, "text": "Define the metric here."},
        ],
    )
    result = cli(paper, "--reading-round", "original")
    report = result["reading_comparison"]
    assert not result["issues"] and report["base_to_target"] == []
    assert report["record_impact_since_reading"] == ["rank"]
    removed, inserted = report["reading_to_target"]
    assert removed["before"][0]["version"] == 1 and not removed["after"]
    assert inserted["after"][0]["version"] == 2 and not inserted["before"]


def test_metadata_only_change_is_distinct_from_missing_text(paper):
    freeze(paper, "new", "short", passage(SHORT), purpose="Explain a new use.")
    with paper.transaction() as s:
        report = workflow.check(s, reading_round="short")["reading_comparison"]
    assert report["reading_to_target"] == []
    assert report["record_impact_since_reading"] == ["contrast", "rank"]


def test_later_loss_of_another_file_is_visible_without_reading_its_contents(paper):
    legend = paper.path / "packet/legend.txt"
    legend.write_text("Private legend. Districts served.")
    freeze(paper, "illustrated", "short", passage(SHORT))
    prior = sha(legend.read_bytes())
    legend.unlink()
    (paper.path / "CURRENT.md").write_text("Check the stand-alone edition.")
    freeze(paper, "abridged", "illustrated", passage(SHORT))
    report = cli(paper, "--reading-round", "illustrated")["reading_comparison"]
    assert report["base_to_target"] == report["reading_to_target"] == []
    assert report["rules_changed_since_reading"]
    assert report["other_files_since_reading"] == [
        {"path": "legend.txt", "before_sha256": prior, "after_sha256": None}
    ]
    assert "Private legend" not in json.dumps(report)


def test_one_candidate_can_have_different_immediate_and_cumulative_edits(
    paper, tmp_path
):
    candidate = tmp_path / "new.md"
    candidate.write_text(passage(SHORT).replace("therefore ", ""))
    report = cli(paper, "--candidate", candidate, "--reading-round", "original")[
        "reading_comparison"
    ]
    (immediate,) = report["base_to_target"]
    (cumulative,) = report["reading_to_target"]
    assert [r["intent_id"] for r in immediate["before"]] == ["contrast"]
    assert [r["intent_id"] for r in cumulative["before"]] == ["rank", "contrast"]
    assert cumulative["before"][0]["visible"] == LONG
    assert cumulative["after"][0]["visible"] == SHORT


def test_failed_edition_is_never_compared_as_empty_text(paper, tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text(passage("A fragment"))
    result = cli(paper, "--reading-round", "original", "--candidate", bad, code=1)
    assert result["reader_text"] == ""
    report = result["reading_comparison"]
    assert "sentence_count" in report["unavailable"]["target"]
    assert report["reading_to_target"] is None and report["base_to_target"] is None


def test_failed_historical_check_does_not_contaminate_reader_text(paper):
    freeze(paper, "bad", "short", passage("A fragment"))
    freeze(paper, "fixed", "bad", passage(SHORT))
    result = cli(paper, "--reading-round", "bad", code=1)
    assert not result["issues"] and result["reader_text"] == SHORT + "\n" + USE + "\n"
    report = result["reading_comparison"]
    assert report["unavailable"] == {"reading": ["sentence_count"]}
    assert report["reading_to_target"] is None


@pytest.mark.parametrize(
    "path", ["CURRENT.md", "packet/main.md", "manifest.json", "round.json"]
)
def test_reference_round_is_reverified(paper, path):
    old = paper.path / "rounds/original" / path
    old.write_bytes(old.read_bytes() + (b" " if path != "round.json" else b"x"))
    with paper.transaction() as s, pytest.raises(ValueError):
        workflow.check(s, reading_round="original")


def test_never_fall_back_to_the_latest_round_or_another_file(paper):
    assert "unknown frozen round" in cli(paper, "--reading-round", "unknown", code=2)
    with (
        paper.transaction() as s,
        pytest.raises(ValueError, match="invalid identifier"),
    ):
        workflow.check(s, reading_round="../original")
    freeze(paper, "other", "short", passage(SHORT), manuscript="other.md")
    with (
        paper.transaction() as s,
        pytest.raises(ValueError, match="different manuscript"),
    ):
        workflow.check(s, reading_round="original")


def test_duplicate_round_id_cannot_shadow_a_reference(paper):
    ledger = paper.path / "ledger.json"
    state = read_json(ledger)
    state["rounds"].insert(0, state["rounds"][0])
    ledger.write_bytes(dump(state))
    assert "duplicate frozen round" in cli(paper, "--reading-round", "original", code=2)


@pytest.mark.parametrize("edit", ["CURRENT.md", "packet/main.md"])
def test_supplied_candidate_cannot_hide_a_changed_base(paper, edit):
    human = paper.path / edit
    human.write_text("New author input.")
    with paper.transaction() as s, pytest.raises(ValueError, match="stale base"):
        workflow.check(s, paper.path / "packet/main.md", reading_round="original")
    assert human.read_text() == "New author input."
