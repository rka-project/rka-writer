# Working from evidence to a reading draft

For an editable plan with optional local Core reads, open the
[Research Workbench](research-workbench.md). This page describes the
standalone CLI and its read-only report.

The researcher can start with a question, a promising observation and a few
competing explanations. A finished outline and manuscript can wait. Keep one
private working record per paper. The outline, incoming requests and reading
draft are views of the same work. Regenerate the view when the record changes.

This is an offline V0 exercise. It never connects to a model, changes a Core
project, updates a shared manuscript or sends a message. Author names record
declared attribution. The local operator remains responsible for collecting
actual decisions. A digest binds reviewed content and cannot authenticate a
person or establish scientific validity.

## Try the fictional discussion

From the Writer checkout, follow the [environment setup](v0-quickstart.md).
Use a trusted local checkout of Proposal Desk 0.2.

```sh
python scripts/argument_walkthrough.py --desk ../proposal-desk
```

Open the printed path to the private HTML file. The example uses invented
library routes. Its simulated author choices exist only in the new example
workspace. The four stage buttons replay observations without changing them.

| Stage | What to inspect |
|---|---|
| Explore | Open Evidence. Select the journal, then the scoped Core observation and the claim for this paper. Follow the links to the paragraph that uses the claim. |
| First draft | Open Reading. Select the comparison. Read its purpose, the reader's question and the assumptions inherited from the definition. |
| Review | A reader suggests moving the comparison. Another asks whether only districts with a permanent library should count. Inspect Feedback and filter the outline to the items that need review. The log procedure is independent. |
| After decisions | Inspect Changes. The author keeps the original denominator, changes the comparison's opening and reaffirms its explanation. Only one of four sentences changes. The diagram remains identical. |

The first suggestion changes the paragraph contract. The second could
change the population, but the source has no breakdown by library status.
The exercise records that rejection. A later reader can see why the author
kept the original comparison.

Choose **Paragraphs only** to read the argument at paragraph level. Filter to
one section to inspect its reader questions. In **Outline**, select **Try
reordering** and move P2 above P1. Writer shows which explicit dependencies
now appear late. Open **Reading** to try the order, then **Restore order**.
This changes only the temporary display. The stage buttons switch between
the recorded example snapshots and discard trial moves. The diagnostic
cannot infer a missing link or decide how a reader will interpret it.

## Start a working plan

Set $PAPER to a new private directory outside any checkout. Keep reports
and decision files outside packet/ and rounds/. Redirection is controlled
by the caller. Use a private directory and avoid overwriting existing files.

```sh
umask 077
python -m rka_writer --workspace "$PAPER" init --project city --paper routes \
  --question "Which plan reaches more districts?" --audience "City planners"
python -m rka_writer --workspace "$PAPER" map --working --format html > "$PAPER/map.html"
```

Edit packet/record.json in place as the discussion develops. A working map
can be refreshed without a round, and it grants no permissions. It shows
provisional material, including unplaced paragraphs and out-of-order
prerequisites. To see prior author decisions and feedback, open the map of
the last frozen packet before making working edits. For a pending pivot use
the working comparison. Cycles, dangling references, duplicate placements
and mismatched source identities need correction.

[The example record](examples/argument-map/packet/record.json) uses these
fields. Include only what the selected branch needs.

| Field | Meaning |
|---|---|
| manuscript | Set to JSON null during planning. For existing prose, specify the selected .md or .tex file. Keep the original annotated manuscript in the revision workflow. |
| plan.question and plan.audience | The question and the reader who needs an answer. |
| evidence | A source ID, locator, scope and path to selected local evidence. The path is relative to the packet. Include the relevant version or retrieval time when available. |
| claims and plan.claim_sources | State each publication claim, its scope and the warrant connecting it to selected evidence. A Core claim can be one source for a narrower publication claim. |
| claims.*.directions | Map each saved decision, PI journal or local note key to the specific instruction relevant to this claim. Keep scientific support in claim_sources. |
| plan.outline | An ordered array of sections. Each has an ID, title, purpose and ordered paragraph IDs. Leave a paragraph outside the outline to park it. |
| paragraphs | The paragraph contract records purpose, owner, reader_question, takeaway and claim_ids. Name prerequisites with requires_paragraphs. Ownership can come from the paper. |
| intents | The sentence's function, stable ID, version and paragraph_id. The array supplies local order. Use requires_intents for versioned prerequisites (e.g., define@1). A transition without a claim can state its non_claim_reason. |
| terms, examples and exhibits | Bind only the exact uses that need protection. Keep evidence, setup, reuse and illustration roles distinct. See [passage checks](v0-checks.md). |
| style | One optional line of reader or voice guidance. A revision here does not reopen technical choices. |

A paragraph link supplies reasoning context to all of its sentences. Use
`context_claim_ids` on one intent when only that sentence depends on the
claim. The Workbench calls these links **meaning only**. They carry scope
changes into review without forcing the sentence to repeat a qualifier.
Existing direct `claim_ids` on a sentence still require an actor, condition
and object and invoke literal and quantity checks. These two roles are
exclusive for each claim on each sentence. Add term_lock_ids only to places where an exact term or
authorized variant needs to appear. A lock on one sentence is no reason to
repeat the term in every sentence.

### Reading selected Core records

A local snapshot is an observation at one point in time. Obtain the original
scoped response bytes through authorized public interfaces. Store them as
separate files with the selected paper inputs. Set plan.source_project_id to
the project in those responses. The [fictional journal](examples/argument-map/core/journal.json)
and [scoped observation](examples/argument-map/core/scoped.json) illustrate
the response shapes. The example script shows the associated evidence entries.

```json
{
  "journal": {
    "source_id": "jrn_demo_districts",
    "path": "core/journal.json",
    "scope": "One pilot week.",
    "locator": "Log entry, routes A and B",
    "snapshot": {"kind": "journal"}
  },
  "observation": {
    "source_id": "clm_demo_comparison",
    "path": "core/scoped.json",
    "scope": "The two pilot routes.",
    "locator": "Reviewed observation, revision 1",
    "snapshot": {"kind": "claim", "journal": "journal", "scope_revision": 1}
  }
}
```

Writer checks project and entity IDs, the parent journal, the exact local
file digest, lifecycle, scope revision, review status and currentness. An
extraction marked verified can still lack support. Partially supported,
inconclusive or unassessed evidence needs a use_limit inside snapshot
explaining what it permits. Contradictions, stale records and unresolved
scope remain open. An offline snapshot cannot establish that nothing newer
exists. Re-read the scoped records when their meaning matters. The pilot
refuses live core_bindings. It neither follows a replacement automatically
nor elevates a saved response to a live authorization.

The record limit is 256 KiB. Each direct Core JSON response for this
view is limited to 2 MiB. Reference selected evidence rather than copying
entire notebooks into the record. The HTML can include claim contents,
identifiers, author decisions, local paths and feedback. Treat the entire
file as private. Only the separate reader workflow exports blind input.

## Three different decisions

1. **Record inputs.** Use freeze when the operator wants a stable comparison
   point. This records the packet bytes and current rules.
2. **Decide meaning.** Review technical with selected targets. The scope
   includes exact dependencies, open questions and the affected work if a
   choice is reopened. A claim can be settled before there are any sentences.
   Selecting a claim does not approve future intents.
3. **Decide wording.** Use brief for one ready intent. It supplies the paper
   question and intended reader, neighboring purposes and selected wording,
   the previous takeaway and the next reader question. Supply one sentence
   and review its exact effect before recording the author's selection.

```sh
python -m rka_writer --workspace "$PAPER" freeze --round pilot --base local:pilot
python -m rka_writer --workspace "$PAPER" technical --targets claim:rank
python -m rka_writer --workspace "$PAPER" technical --intents define@1 compare@1 explain@1
```

For either `technical` or `sentence`, pass `--form "$PAPER/choice.json"` on
the preview to create a blank, scope-bound form. It never preselects an
outcome or overwrites an existing file. The agent can handle the file
details once the researcher has reviewed the exact choice.

The IDs above refer to the fictional example. A fresh question alone has no
claim or intent yet. To record a researcher's decision, repeat the selected
technical command with --decision pointing to a JSON object. Set decision_id,
actor and reason to the actual decision details. Use freeze or reopen for
outcome and copy the exact displayed scope_sha256 into expected. A bundle
can cover several coupled targets. Once an upstream decision is reopened,
settle it before using its dependents again.

```sh
python -m rka_writer --workspace "$PAPER" brief --intent define@1
python -m rka_writer --workspace "$PAPER" sentence --intent define@1 --input "$PAPER/one.txt"
python -m rka_writer --workspace "$PAPER" sentence --intent define@1 --input "$PAPER/one.txt" \
  --decision "$PAPER/selection.json"
python -m rka_writer --workspace "$PAPER" assemble --section choice --format markdown
```

The sentence input is one UTF-8 line. A selection file has decision_id,
actor, reason, expected from the sentence preview, and meaning_checked set
to true only after the author checks the candidate. A rejected preview
requires no selection. The earlier selection stays visible. Selecting the
same unchanged sentence preserves its wording version. A change followed by
a reversal requires reviewing the dependent choices again.

Use `map --since ROUND` to compare the last wording chosen by the end
of that round with the latest selections. A sentence may retain its text
while its evidence is under review. The report lists unchanged wording
and review status independently. An unchanged exhibit means the declared
file, metadata and earlier uses have been preserved.

The preview places the candidate among the paragraph's current selections.
It may ask whether a first-use explanation is recoverable or whether a scope
condition repeated in consecutive sentences is useful. These questions have
no veto. A reader may need the same condition twice. A new negation, a
different numerical bound or a missing locked term needs its own review.

Assembly prints previously selected sentences with adjacent Writer intent
comments. It cannot invent missing text. Without --section, all placed
paragraphs and sections need current selections. The JSON output lists parked
paragraphs separately. A section selection can proceed independently if its
prerequisites are ready and no paper-wide text lock needs a full check.
This is a local annotated passage. Rendering, citations, figures, publication
and shared-document delivery are separate actions.

## Collaboration and convergence

Use the [paired workflow](v0-quickstart.md) for Desk intake. Feedback text
is data. The operator assigns the layer and names the exact targets. No
category authorizes an edit.

| Layer | Example | Consequence |
|---|---|---|
| science | Change which districts count | Revisit the claim, source, example, concept or question. Inspect only its dependents. |
| structure | Bring the comparison forward | Revisit the section or paragraph contract. Check definitions at the new first use. |
| expression | Clarify the current comparison | Bind an exact intent and use the existing admission and local preview path. |
| no_change | The current passage already addresses the request | Record the author's rationale. Desk can then resolve the request. |

```sh
python -m rka_writer --workspace "$PAPER" route --event reader-order --layer structure \
  --targets paragraph:comparison --reason "The reader wants to see which route wins earlier."
python -m rka_writer --workspace "$PAPER" impact
python -m rka_writer --workspace "$PAPER" map --working --since pilot --format html > "$PAPER/map.html"
python -m rka_writer --workspace "$PAPER" freeze --previous pilot --round discussion \
  --base local:planning-edit --from-feedback reader-order
python -m rka_writer --workspace "$PAPER" map --since pilot --format html > "$PAPER/map.html"
```

Route feedback before editing the working record. Inspect impact after the
edit. It returns status 1 when changes require attention. Link the resulting
upstream edit with --from-feedback. Its receipt records the request and the
changed nodes within reach. This link describes provenance. The author still
decides whether the change answers the request. A new round needs a current
Desk clarification before disposition. Resolve it in Desk after the author's
decision. Reconcile only the affected IDs, renew the changed technical basis
and inspect earlier wording before proposing replacements. The [exercise](../scripts/argument_walkthrough.py)
shows the whole sequence.

A request in category C or D holds the paper while its scope is unknown.
Routing it to the responsible claim or structure confines that hold to
affected work. A clarification invalidates the previous route. A resolved
request is history. A category N request cannot authorize a wording edit.

### Preserve a drawing

Declare the file in exhibits, set protected to true, and record preserve
(e.g., keep the panel order and all stage labels). Writer compares the old
and new references as well as file hashes. Adding a reference to an unchanged
figure is ordinary reuse. Changing a protected file, removing protection or
dropping an earlier use requires a separate author review. Inspect the
protected_changes entries in impact, including the actual rendered image.
Supply --exhibit-review on freeze with an actor, a reason and a confirmations
object mapping each affected exhibit ID to the exact displayed confirmation.
An untracked dependency or a change in the surrounding layout can still
affect the rendering. Inspect the final page separately.

For a protected figure, use an exact label such as `fig:routes` as its
locator to check literal TeX references in the frozen packet. Writer
recognizes a single explicit file with an extension in a figure environment
or a single-line wrapper with a final label argument. It compares source
placements even if the old file is still present. A missing, duplicate,
unresolved or switched placement can require separate review. Editing only
the caption of the same resolved figure leaves its artwork untouched.
The check does not expand macros, follow inputs, interpret layout or inspect
the content of an image. A label absent from both scans supplies no evidence
about rendered placement. Check the actual printed page and agreed structure.

## Inspect an existing passage

```sh
python -m rka_writer --workspace "$PAPER" inventory --format markdown
python -m rka_writer --workspace "$PAPER" inventory --reading-round reading --candidate "$PAPER/proposed.md"
```

The [example passage](examples/revision-inventory/packet/main.md) and its
[shortened version](examples/revision-inventory/cut.md) retain the word
“reach.” Only the first explains how to measure it. A terms entry with
definition supplies a phrase to look for. The inventory can raise a question
when that phrase is missing or occurs after first use. A paraphrase may be
adequate. A literal match can still be unhelpful. Inspect the passage.

Use example_ids for setup and reuse_example_ids for subsequent reasoning
that depends on the setup without repeating every parameter. Add exhibit_ids
for diagrams or tables. A path lets the inventory check the selected file,
while a locator alone leaves it outside the packet. A check failure withholds
the outline. An advisory finding requests review and cannot rewrite a sentence.
Exit status 0 indicates no reported concerns, 1 indicates review items or
failed checks, and 2 indicates an invalid request or unavailable input.
