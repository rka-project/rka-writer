# Writer V0 and Proposal Desk 0.2

For research planning, try the [local Workbench](research-workbench.md)
or [start from a question in the CLI](v0-argument-map.md).
The same guide covers the read-only HTML map, technical decisions before
prose, supplied sentence choices and the revision inventory.

Start with one passage whose meaning matters. The local pilot keeps a private
history of feedback, author decisions and exact candidate files. It never
generates prose, runs a model, writes back to Core, updates the shared
manuscript or sends a reply. The working packet stays under your control.

## Run the fictional example

Use Python 3.11 or 3.13 on macOS or Linux. Run these commands from the
Writer checkout in a dedicated environment. Use trusted local checkouts
of Proposal Desk 0.2, Fu Research Suite and review-academic-writing. The
example assumes sibling directories. Override the paths if necessary.

```sh
python -m pip install -r requirements.txt
python scripts/paired_walkthrough.py --desk ../proposal-desk --suite ../fu-research-suite --reviewer ../review-academic-writing
```

The script creates a fresh temporary workspace and prints its location.
To keep the run, pass `--workspace` with a new private directory outside Git.
Only the [fictional packet](contracts/revision-handoff-v1/example/packet/main.tex)
is used. The exercise invokes both CLIs in separate processes. It checks
duplicate intake, a no-change decision, reopening and refusal of a stale
resolution. It compiles supplied wording into a plan, compares the native
Suite candidate and diff to the fixture, uses Reviewer's offline indexer,
imports a fictional observation and records a fictional author decision.
One document update remains pending by design.

The [system diagrams](architecture/revision-handoff.md) explain the ownership
boundary. The [exchange](contracts/revision-handoff-v1/README.md) remains a
proposal. Only this local profile is exercised here.

## Prepare your own packet

Set `PAPER_DIR` to a new private directory outside any checkout. Do not
place it in a shared manuscript folder. Use a separate workspace per paper.

```sh
python -m rka_writer --workspace "$PAPER_DIR" init --project my-lab --paper study
```

Read the generated [protocol](../rka_writer/PROTOCOL.md). Replace the current
rules in `CURRENT.md` when they change. Put only selected inputs into
`packet/`. The entire directory will be copied, including hidden files.
Place incoming request, review and decision JSON outside it.

- Put the annotated passage in `main.tex` or `main.md`. For another relative
  name set `manuscript` in `record.json`. Use one sentence per line immediately
  after its source comment. See [syntax and coverage](v0-checks.md).
- Complete the generated `packet/record.json`. The [example record](contracts/revision-handoff-v1/example/packet/record.json)
  illustrates the shape. Never copy fictional approvals to a real paper.
  For each edited intent record its exact version, author-approved meaning,
  paragraph role, owner, evidence uses and applicable terms. Its decision ID
  must resolve in `approvals` to the actual actor, locator, `meaning_only`
  authority and exact `target` such as `timing@1` or explicit `targets` list.
- Include `basis.md` or the files named by the selected evidence uses.
  Record source IDs, scope and locators. Check the actual evidence separately.
  The offline pilot accepts local evidence only. It cannot verify live Core
  currentness and refuses admission for declared Core bindings.

V0 limits the record to 256 KiB and current rules to 8 KiB. These are pilot
limits. Keep one line of style guidance. The separate ledger grows with the
events. All files are local plaintext. Use one trusted operator at a time.

### Keep a repair local

Before admission, check the latest passage and the author's last decision.
State the reader's difficulty, the permitted target and what stays fixed.
For example, clarify the unit in the selected sentence while preserving the
approved paragraph order and figure. If a collaborator already clarified
it, use the no-change path below. Otherwise preview only the selected intents.

At review, inspect the diff for unrelated edits and locate the answer in
the visible result. If a figure matters, check the rendered document separately.
Record any missing context in the review or decision reason. V0 handles plain
passages. Keep artwork and page layout changes outside this command sequence.
[Try the manual cases](evaluation/explanation-review.md#test-the-scope-of-a-repair).

### Check names before closing the round

For each affected term, compare new wording with the approved definition
even if the locked word is still present. Check the first use and related
captions, table labels and artwork in the visible draft. Record conflicting
names and unchecked material alongside the finding. Use the
[manual review](design/language-and-revision-protocol.md#term-locks-across-revisions)
for these judgments. If a new name changes the unit or scope, return to
the author before changing the term record.

### Optional manual review for a shortening request

Follow the [proposed explanation review](rfcs/0005-explanation-before-compression.md)
on one affected passage. During drafting, keep page limits out of wording
decisions. Use the existing paragraph purpose for the reader's question and
intent text for the step that answers it. When the author selects a reading
version, record its exact reference and scope in the current rules for the
next round. Preserve the frozen version.

Later, compare the revised passage with both that reference and the current
base. For example, suppose the author selected the base of round `r1` and
you are now working in a later round. Run the command for the target you have.

```sh
python -m rka_writer --workspace "$PAPER_DIR" check --reading-round r1
python -m rka_writer --workspace "$PAPER_DIR" check --candidate "$PAPER_DIR/shorter.tex" --reading-round r1
python -m rka_writer --workspace "$PAPER_DIR" check --preview p2 --reading-round r1
```

The first command checks the current frozen base, the second a supplied
file, the third a replayed preview. The [private comparison](v0-checks.md#compare-a-selected-reading-round)
shows both sets of changes without updating the ledger. In particular, an
empty `base_to_target` can accompany a nonempty `reading_to_target`.
Locate the answer before the reader needs it. If it depends on a figure,
inspect the actual edition. Include any loss or unassessed context in the
review and disposition. [Try the fictional cases](evaluation/explanation-review.md)
before using private material.

## One round

Use an observed revision or an explicit local snapshot label. The commands
below use example IDs. Keep your inputs outside the frozen packet.

```sh
python -m rka_writer --workspace "$PAPER_DIR" freeze --round r1 --base local:01
python -m rka_writer --workspace "$PAPER_DIR" check
python ../proposal-desk/desk.py request --workspace "$PAPER_DIR" --id req-1 --input "$PAPER_DIR/request.json"
python ../proposal-desk/desk.py handoff --workspace "$PAPER_DIR"
python -m rka_writer --workspace "$PAPER_DIR" admit --id a1 --requests req-1 --intents timing
python -m rka_writer --workspace "$PAPER_DIR" preview --id p1 --admission a1 --replacements "$PAPER_DIR/wording.json"
python -m rka_writer --workspace "$PAPER_DIR" check --preview p1
```

Use the `payload` of a [request](contracts/revision-handoff-v1/example/revision-events.json)
as the input shape. Desk assigns the event ID separately from the request ID.
Pass current **event IDs** to Writer. For an already satisfied request, skip
admission and preview and run `scope --requests req-1` directly. A C or D
request needs clarification. A hold on the same topic blocks editing. For
unrelated holds, supply `--unrelated` with a JSON map of each open C/D event
ID to the reason its scope does not overlap.

`wording.json` maps every admitted intent ID to one supplied sentence.
For example, `{"timing":"The timer reported latency below 12 ms in the lab."}`.
Writer binds the exact spans and sources. You can pass `--plan` with a native
Suite v1 plan instead. Keep one admission and one candidate bundle per round.
See [native tools and outputs](v0-adapters.md) for the paths and checks.
Inspect `rounds/r1/preview/changes.diff` and the candidate in context.
The preview command records artifacts, even when they need correction.
`check --preview` replays the files and reports blocking findings.
`check --candidate PATH` only compares a supplied revision to the frozen base.
Exit 1 reports issues or impact, exit 2 means the command stopped.

## Independent feedback and the author decision

```sh
python -m rka_writer --workspace "$PAPER_DIR" reader --preview p1 --reviewer ../review-academic-writing
python -m rka_writer --workspace "$PAPER_DIR" review --id review-1 --preview p1 --reviewer ../review-academic-writing --input "$PAPER_DIR/review.json"
python -m rka_writer --workspace "$PAPER_DIR" scope --preview p1 --form "$PAPER_DIR/choice.json"
# Pause here. Show the diff and findings to the author and complete their decision.
python -m rka_writer --workspace "$PAPER_DIR" decide --id disp-1 --input "$PAPER_DIR/choice.json"
python ../proposal-desk/desk.py resolve --workspace "$PAPER_DIR" --id closed-1 --previous req-1 --disposition disp-1
```

Only share the checked visible edition in `blind/reader.txt` with a blind
reader. The private coordinator retains the packet and mapping. The first
two commands are optional for an ordinary revision. To record a supplied
review, copy the digest fields from `reader` into a private report. Add
`reader`, `run_id`, `coverage`, `findings` (candidate ID, block ID and exact
quote), `verdict` and `stop` from the [review payload](contracts/revision-handoff-v1/README.md#preview-and-review).
The importer compares the report against the selected candidate. It cannot
authenticate the reader or infer what they understood.

The optional `--form` creates a new, incomplete JSON file with exact scope
and finding IDs filled in. It never selects an outcome. The author supplies
a name in `actor` and, in the single item under `decisions`,
a fresh `id`, `reason`, `outcome` and `finding_actions`. Outcomes are `accept`,
`reject`, `no_change`, `defer` and `reopen`. Give a reason and action for every
finding, keyed by `review_id` and `candidate_id`. Use an empty array without
findings. Acceptance requires the author's explicit `meaning_checked: true`.
Read the displayed diff, findings and candidate first. Decisions record
supplied attribution, with no identity verification. A changed verdict,
unresolved meaning or missing evidence requires a fresh decision and round.

For a split or merge, the record names retired and replacement intents.
An asserted preservation can reuse one prior approval bundle. Import a
separate fidelity report with `verdict` set to `preserved` and the exact
groups in `audited_remaps`. Name the original `editor` in the decision.
A meaning-changing remap needs a new decision covering the destination
intents. A preserved label alone is insufficient.

## Resume or pivot

Run `status`, `impact` and Desk's `handoff` from either client. The private
`ledger.json` records events in order. Events are schema checked, scoped to
this paper and bound to the frozen manifest. An identical retry uses the
same deterministic JSON encoding. The file lock serializes ledger writes,
not manual edits to the input. Do not edit the ledger or frozen files.

1. Preserve author edits in the working packet. Compare the before/after
   alignment and affected dependencies. Update the small record with the
   author's interpretation. Do not auto-rewrite text. Record a bypass using
   `debt --intents timing --reason "Review after the meeting"`.
2. Reconcile pending and unknown deliveries in Desk before advancing. Use
   `freeze --round r2 --previous r1 --base local:02`. The previous round is
   retained. Changes to dependencies create debt for affected intents.
3. Once reviewed, use `reconcile --actor NAME --reason "..." --intents timing`.
   A global rules change requires `--intents '*'`. Carry forward open
   requests through Desk clarifications linked to their prior event. Review
   exact meaning and create a fresh preview. Never infer publication from an
   accepted disposition.

## What has been checked

Local tests exercise the shared schema, offline CLIs, changed inputs,
protected context, blind edition, remaps, author decisions and recovery.
A private retrospective probe compared 76 pairs of file versions. It
matched changed plain sentences by text similarity, using temporary intent
labels and quantity declarations inferred from the older text. Ten pairs of
sentences failed the baseline check and were excluded. Of 186 remaining
sentence pairs, 14 triggered a negation check and five triggered quantity
checks. The pairs can include repeated edits. The flags have no independent
ground truth. They are not an error rate. One historical change also replayed
exactly through a simulated admission, native preview and clean reader index.
No prospective researcher trial or general semantic equivalence test has run.
