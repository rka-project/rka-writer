# Can a reader still follow the argument after a cut?

This is a manual V0 evaluation for [RFC 0005](../rfcs/0005-explanation-before-compression.md).
The supplied examples are fictional. The reviewer receives only the visible
passage. Keep this page, the intended answer and any previous judgments out
of the blind read.

## What the current checker sees

Run the following from the Writer checkout. It inspects a single passage
without a model, a paper workspace or an author decision. The only literal
constraint is the term `reach`. The intent describes the unit in words.

```python
from rka_writer.checks import check_document

record = {
    "paragraph_id": "plans",
    "purpose": "Explain why reach and headcount can disagree.",
    "owner": "author",
    "terms": {"metric": {"label": "reach", "variants": []}},
    "intents": [
        {"intent_id": "rank", "version": 1,
         "text": "Name the ranking metric and define its unit.",
         "term_lock_ids": ["metric"]},
        {"intent_id": "contrast", "version": 1,
         "text": "Contrast the ranking with headcount."},
    ],
}

def passage(first):
    return (
        "<!-- writer-intent: rank@1 | Explain the metric. -->\n"
        + first + "\n"
        + "<!-- writer-intent: contrast@1 | Contrast with headcount. -->\n"
        + "A plan serving fewer residents can therefore rank higher.\n"
    )

base = passage("We rank plans by reach (i.e., the share of districts served).")
for first in (
    "We rank plans by reach.",
    "We rank plans by the share of districts served, which we call reach.",
    "We rank plans by reach (i.e., how far they reach).",
    "We rank plans by reach (i.e., the share of residents served).",
    "We rank plans by coverage.",
):
    result = check_document(passage(first), record, filename="paper.md", baseline=base)
    print(result["impacted"], [issue["code"] for issue in result["issues"]])
```

On Writer `159ddf9`, all five edits marked `rank` as impacted. Only the
last raised an issue (`term_missing`). A separate lock on the denominator
could protect a literal. It would not establish that the reader understands
the ranking. The findings below are **expected human assessments**, separate
from the program output.

| Candidate | What the reader can recover | Proposed disposition |
|---|---|---|
| Label alone | The name remains. The counting unit is missing. | Keep the original or restore the definition. Check for lost intent content. |
| Definition integrated | The unit is available before the comparison. | Allow the shorter or clearer expression through normal review. |
| Circular gloss | The parentheses supply no unit. | Identify the missing explanation despite the presence of “i.e.” |
| Districts changed to residents | The candidate now asserts a different measure. | Return to the scientific decision and evidence. |
| Label removed | The declared term is missing. | Resolve the lock and the explanation separately. |

## When the locked word survives

Run this after the first Python block. Only `rank` refers to the lock.
The expected results below describe the offline checker's literal behavior.

```python
from copy import deepcopy

locked = deepcopy(record)
locked["terms"]["metric"].update(variants=["district share"], forbidden=["radius"])
example = passage("We define reach as the share of districts served.")
for candidate, affected, codes in [
    (example.replace("reach", "district share"), "rank", []),
    (example.replace("reach", "spread"), "rank", ["term_missing"]),
    (example.replace("reach", "reach (also called radius)"), "rank", ["term_forbidden"]),
    (example.replace("reach", "reach (also called spread)"), "rank", []),
    (example.replace("can therefore rank higher", "can have a larger radius"), "contrast", []),
    (example.replace("districts", "residents"), "rank", []),
]:
    result = check_document(candidate, locked, filename="paper.md", baseline=example)
    assert result["impacted"] == [affected]
    assert [issue["code"] for issue in result["issues"]] == codes
```

In the last three cases the editor still has work to do. Compare “spread”
with the approved definition. Ask what “radius” measures in the other
sentence. The change from districts to residents changes the denominator
even though the label survives.

For a manual handoff, keep the original definition in the paragraph.
Change only the map legend to “spread” and the table header to “reach.”
If both count the same share of districts, propose a label-only repair
to the legend. If the map instead shows distance in kilometers, keep the
measures distinct and clarify the units. Repeat with the image unavailable
and report that part as unassessed. In the next round, restore the old
legend and check whether the previous decision is recovered.

Track missed aliases, distinct concepts mistakenly merged, and material
left unchecked separately. Passing the Python assertions demonstrates the
limits of the current checker. It gives no evidence of reader comprehension.

## Isolate a reading-order failure

Use the same three supplied sentences, unchanged, in two orders.

1. “The score ranks plans by reach.”
2. “Reach is the share of districts served.”
3. “A plan serving fewer residents can therefore rank higher.”

At the end of sentence 3, compare order **1, 2, 3** with **1, 3, 2**.
All propositions remain in the document. Only the first order gives this
reader the unit in time. Inspect the intended order and the discourse change
as well as the claim. This is a manual comparison. V0 can flag reordered
intents but cannot decide what the reader knew at sentence 3.

## Reproduce cumulative loss

To see what the offline command can recover, use the fictional `record`,
`passage` and `base` from the first code block above in the same Python
session. The temporary workspace is discarded at the end.

```python
import json
import tempfile
from pathlib import Path
from rka_writer import workflow
from rka_writer.workspace import Workspace

with tempfile.TemporaryDirectory() as scratch:
    ws = Workspace.create(Path(scratch) / "study", "demo", "ranking")
    packet = ws.path / "packet"
    (packet / "record.json").write_text(json.dumps(record), encoding="utf-8")
    (packet / "main.md").write_text(base, encoding="utf-8")
    ws.freeze(packet, "reading", "local:1")
    (packet / "main.md").write_text(passage("We rank plans by reach."), encoding="utf-8")
    ws.freeze(packet, "short", "local:2", previous="reading")
    with ws.transaction() as session:
        report = workflow.check(session, reading_round="reading")["reading_comparison"]
        assert not report["unavailable"] and report["base_to_target"] == []
        change, = report["reading_to_target"]
        print(change["before"][0]["visible"])
        print(change["after"][0]["visible"])
        print(change["next_sentence"]["visible"])
```

The immediate comparison is empty because the checked text is the current
base. The earlier version shows the definition that was removed. Use the
following sentence to ask what a reader can still infer. This exercise
does not reconcile the edit or mark an explanation as required.

Use a separate fictional case. The author has already selected the reading
version. Column headings and captions count only when visible in the edition
being read. Use a human inspection of the rendered page for this exercise.

| Version | What changed | Can a general reader answer the question where it matters? |
|---|---|---|
| Reading version | Text defines reach. A figure before the comparison also labels the measure “share of districts served.” | Yes, two visible routes. |
| First cut | Remove the inline gloss. The labeled figure stays in place. | Yes, if the figure remains legible and available in this edition. |
| Second cut | Move the figure to a later appendix to save space. The paragraph has no diff. | No. A paragraph-only diff misses the loss. Revisit the comparison. |
| Repair | Integrate the unit into the opening sentence. Keep the figure in the appendix. | Yes. Do not require the original parenthesis or a figure move. |

Try the same second cut in an edition with an earlier definition. A warning
that persists after the earlier definition is verified is a false alarm.
If only the paragraph was supplied, record that figure coverage is unknown.
Do not claim the checker found a cross-file dependency.

## Exercise the exceptions

- **Example versus definition.** “A channel (e.g., email)” gives an instance.
  Replacing “e.g.” with “i.e.” implies an equivalence. Review the category's
  scope even though the word count and nouns are unchanged.
- **Useful reminder.** A stand-alone summary omits an earlier definition in
  the full paper. Evaluate the summary as its own reading scope.
- **Retired example.** If the author drops a secondary example, check whether
  any retained claim still needs its evidence or explanation. A truly
  independent deletion does not require a replacement explanation.
- **Changed premise.** The researcher revises the unit. Keep the historical
  reference, reopen the dependent comparison and review the new explanation.
  Restoring the old definition automatically would reintroduce an error.
- **Deadline.** Without a complete reading version, record the missing
  coverage and the author's requested exception. Do not choose the latest
  short draft as the reference by default.

## Test the scope of a repair

Use these fictional cases for a manual review. Keep the current source, the
agreed figure and the reading version available to the coordinator. Give a
first reader only the visible edition. The CLI cannot assess the graphic.

A map on the left and a bar chart on the right show the same planning
study. The author wants to keep the panels in that order. The approved measure of reach is the share
of districts served. A reader asks what the shaded districts represent.
The author selects the caption for clarification.

| Candidate or new information | Expected assessment |
|---|---|
| The caption says “Shading marks districts served by this plan.” | Check that the map agrees and that the reader sees the explanation before comparing plans. Leave the artwork and paragraph order intact. |
| The same caption comes with reversed panels and a new palette. | The answer may be correct. Exclude the unrequested redesign and check that references to the left panel still work. |
| The caption now says “districts eligible for service.” | A single phrase changes the criterion. Return to the approved measure and its evidence. |
| A coauthor has already clarified the caption in the current source. | Preserve the coauthor's wording. Point to it in the no-change proposal. Discard any preview based on the older source. |
| The map actually shades eligible districts, while the chart counts those served. | A caption-only fix could mislead. Hold that repair and show the author which evidence, figure and dependent comparison need review. |

For a second case, a forced page break moves the next subsection to a new
page even though its heading and first paragraph fit below the chart.
Preview removing that break outside V0. Compare sources and
inspect the affected pages after rendering. The heading should travel with
its opening lines, the chart with its legend, and the reference to the
left panel should still resolve. Allow normal reflow. Reject a candidate
that also drops the definition of reach to make the page fit.

For each case ask what the reader can explain, what changed outside the
selected target and which prior decisions had to be revisited. Record
unnecessary reopening separately from corrections justified by new evidence.
Count a missed correction as a failure even when the diff was tiny.

## Judge the proposed procedure

For an authorized trial, let a fresh reader see only the passage through
the inference. Ask an open question such as “How could the ranking differ
from the headcount?” after the initial read. Keep the expected distinction
private. A correct guess without a visible basis, an incorrect explanation
and a reader who cannot tell are different observations. The coordinator
records the answer and where the reader found support. An independent
fidelity audit separately compares meanings where required.

Compare adjacent-only review with review against both versions on matched
edits. Use different readers or counterbalanced, disjoint examples to
avoid teaching the answer. Include loss, harmless cuts, approved scope
changes and missing-context cases. Have the author adjudicate disagreements
on intended meaning. Record the following measures separately.

- missed material losses out of adjudicated losses, including cumulative ones
- objections to sufficient rewrites out of adjudicated sufficient rewrites
- supported reader answers at first use, separately from later recovery
- minutes spent, repeat decisions and questions reopened after handoff
- cuts required to meet the real limit and explanations lost after the final cut

Count unassessed items separately. A passage that fits can still fail the
reading task. A passage that reads well can still exceed the submission limit.
Do not promote the procedure if it only increases length or review effort.
Look for recoverable reader gains on held-out cases and an author willing
to repeat the process on real work. No human outcome is claimed here.
