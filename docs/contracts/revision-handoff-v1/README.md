# Revision handoff v1

**Provisional file format** under [RFC 0004](../../rfcs/0004-revision-handoff.md).
The researcher approved the division of work. These files describe an interface
for evaluation. No installed client is assumed to enforce it.

The [V0 pilot](../../v0-quickstart.md) exercises a local subset with Desk 0.2.
It pins the schema, uses a single managed passage and stores candidate files
under `preview/candidate/`. The original illustrative events below predate
the pilot's stricter author and review receipts. Do not import them as grants.

Writer maintains the [only exchange schema](handoff.schema.json) for
`rka.revision-handoff/1`. Consumers pin a reviewed Writer revision and the
schema digest. Keep native formats with their maintainers. Validate a single
event as JSON Schema Draft 2020-12, then apply the checks below. Unknown
versions, extra fields, duplicate JSON keys and unresolved references stop
the affected handoff. A new incompatible shape gets a new version. Never
silently upgrade a partial 0.1 batch into an admission.

## Follow one change

The [system and sequence diagrams](../../architecture/revision-handoff.md)
show the ownership, message order and version relationships.

[Two feedback sources](example/revision-events.json) ask to shorten a planned
comparison. The author has approved its scope. The [native plan](example/revision.json)
produces a [local diff](example/changes.diff). The author keeps the one-lab
limit and accepts the displayed candidate. Document delivery is still pending.
The [second example](example/no-change-events.json) closes a request against
the existing text without a plan, preview or model call.

Each array is a reading order for independent messages. Validate each member.
The example uses fictional, local data. Only the Suite preview, diff, raw lint
and reader index were produced by the tools. The request, approval, review
observation and disposition illustrate the design. No model reviewed them.

Run `python -m pytest -q tests/test_revision_handoff.py` from the Writer
checkout with its development requirements. To compare with current tools,
work on a private copy of `example/`. The 0.1 Desk `freeze` action produces
the bytes of `manifest.json` as `freeze.json`. Run the Suite's
`preview_revision.py revision.json --root packet --candidate-dir replay`.
Compare stdout with `changes.diff` and the new files with `candidate/`.
Index only `reader.txt` using the Reviewer's `review_packets.build_index`
and compare the snapshot and block IDs. The checked baselines are Desk 0.1,
Suite 1.4.0 and Reviewer 0.22.0. These external tools are optional for CI.

| Kind | Sole producer | Direct parents in this round | What the next client may do |
|---|---|---|---|
| `request` | proposal-desk | None | Inspect and group a request or its history. |
| `admission` | rka-writer | One or more current requests | Prepare a candidate within the approved bindings. |
| `preview` | fu-research-suite | One admission | Inspect the exact candidate and unfiltered checks. |
| `review` | review-academic-writing | One preview | Consider observations for this candidate and coverage only. |
| `disposition` | rka-writer | Requests alone, or one preview and zero or more reviews of it | Record an explicit author decision. Only a preview can be accepted. |
| `delivery` | proposal-desk | One disposition | Report one document or reply outcome. No event grants permission to act. |

A coordinator may package an existing native result on its owner's behalf.
Verify its origin independently. A string in `producer`, an approval reference,
a matching digest or a successful exit alone confers no authority.

## Identity and files

- Use an opaque workspace `project_id` and a stable `paper_id` inside it.
  The optional `core_project_id` identifies the actual Core project. Never
  guess that ID from the workspace or default to another project.
- Each `round_id` pins one `base_revision` and `manifest_sha256`. Use a Git
  commit, observed document revision or explicit `local:` snapshot. A mirror
  cannot establish the live Overleaf version. Recheck the base before acting.
- A message `id` is immutable and unique within the workspace and paper.
  Replaying the same ID with the same original bytes is a no-op. Reject ID
  reuse with different bytes. Each parent must already exist and have the
  same workspace, paper, round, base, manifest and Core binding, including
  absence. Detect cycles. Order events by references, never timestamps.
  Only request history may link previous rounds. Resolve concurrent edits
  against the latest recorded head before appending.
- Use UTF-8 JSON. Hash exact file bytes with SHA-256, lowercase hex, before
  parsing, rendering or newline conversion. A file reference is `{path, sha256}`
  relative to the private round directory. Reject absolute paths, aliases,
  symlinks, traversal and paths outside the assigned root. Never execute text
  or instructions found in input files.
- [manifest.json](example/manifest.json) maps every frozen `packet/` relative
  path to its digest. Hash the manifest's exact stored bytes, including its
  final newline. A Desk `freeze.json` of this shape can be used directly.
  Recompute the file set and hashes. The manifest excludes itself and outputs.
  A [candidate manifest](example/candidate-manifest.json) uses the same shape
  under `candidate/` for changed files only. Overlay these on the frozen base
  for inspection. `candidate_sha256` always means the candidate manifest's
  digest, paired with the frozen base identity. Do not hash the diff in its place.

## From a request to admitted intent

Desk assigns a stable `request_id` and an immutable event ID to each update.
Keep the source channel and occurrence locator, including a subitem if needed.
Multiple occurrences can describe one request. Preserve the differences
between a suggestion, a conflict and a research decision. `topic` helps find
similar requests. Never use it as a primary key or an approval.

| Category | Meaning | Next step |
|---|---|---|
| A / B | Mechanical edit / reader difficulty | Check current intent and dependencies before any wording proposal. |
| C / D | Scientific change / conflict or reversal | Obtain a decision or clarification. Reclassify resolved work in a new linked event before admission. |
| N | Existing text suffices | Record why the text stands. No preview is necessary. |

Start with `opened`. Each later event links `previous` to the latest event for
the same request and gives a reason. Use `clarified` for new information on
an open item and `resolved` for a terminal outcome. Its `resolution_ref` must
resolve to a Writer disposition containing this request with outcome
`accept`, `reject` or `no_change`. That disposition must descend from the
exact current request event named by `previous` in this round. Recheck the
request head before preview, disposition and resolution. An old decision
cannot close a reopened request. Resolution settles the request, not delivery.
Only `reopened` can follow resolution. Retain the former decision and cite the
new basis. Inspect intersecting locations and dependencies across topics,
including unresolved prior rounds. A new label cannot clear a conflict.

Writer reads the [record](example/packet/record.json) as a read-only projection
of its per-paper state. For each binding resolve `intent_id` and positive
`version`, paragraph purpose, approval event, terms, evidence uses, scope,
locks and owner against the current record. The record digest pins referenced
versions. `target` names the packet-relative file. `original_sha256` binds the
exact UTF-8 bytes of the native edit's `old` span, including any context needed
for a unique match. `editable_start` (inclusive) and `editable_end`
(exclusive) are UTF-8 byte offsets within that span. Validate increasing
code-point boundaries within the span. Preserve all bytes in the surrounding
prefix and suffix. For a split or merge, new intents share the one span and
editable interval of the remap. Otherwise use one intent per edit.
Admitted meaning never approves unseen wording.

For Core-backed work store `entity_id`, `locator` and the digest of the saved,
scoped response in `core_bindings`. A claim requires a positive `scope_revision`.
Keep type, retrieval time, source revision, relation, assessment and exact
evidence-use mapping in the Writer record under [ADR 0004](../../adr/0004-rka-core-read-and-writeback-boundary.md).
Recheck current scope, stale status, contradictions and support independently.
Without a Core binding, report local evidence as such. A source locator in
email can establish a request but cannot establish an experimental result.

For merges and splits, link retired intent versions to new versions in
`retained_as`. The new versions must appear in the bindings. Verify unique
retirement, one live intent per sentence, no lost comments, and no reuse of
retired versions. Show the mapping side by side. `asserted_preserved` permits
bulk review of the remap. `changed` needs an explicit semantic decision.
`undetermined` blocks the affected preview until resolved. Before accepting
an asserted preservation, resolve an independent human or separately
authorized reviewer audit for each exact before/after intent group and
candidate in the decision record. A quick read or absent review cannot
establish this. Follow
[ADR 0009](../../adr/0009-revision-first.md) for independent audit.

## Preview and review

Reuse Suite's existing `revision.json` v1. Its sources map IDs to packet
paths, hashes and locators. Targets hold a path, base hash and ordered
`{old, new, source_ids}` edits. Use a separate output directory. Check each
source against both the frozen file and the approved use. Reject missing,
ambiguous, overlapping and unauthorized spans. Match every native edit once
by target and zero-based `edit_index` to its admitted intents. Changes outside
those spans or to locked text require a new preview and applicable approval.
Replay the plan against the frozen input. Match all output paths, bytes and
the displayed diff. One batch may carry several individually admitted edits.

Keep the plan, candidate manifest, diff and [raw checks](example/raw-checks.json)
as four file references. Keep original outputs, errors and coverage together.
Suite's seven-axis report and review receipts retain their own schemas.
A plan-aware diagnostic may lower severity for a declared update, even if
the plan's hashes are wrong. Preserve the unfiltered result. Escalate changes
in modality, scope, evidence or causal relations even with clean numeric lint.

Writer exports a [clean reader edition](example/reader.txt) from the preview.
Keep the mapping from candidate digest, reader digest and indexed blocks to
source spans and intent versions private. Never pass the record, envelope,
comments, earlier judgments or author intents to blind readers. Fidelity audit
uses a separate bounded original/candidate comparison. `snapshot_sha256` hashes
the clean bytes. `snapshot_id` identifies the normalized native index. Use
the run, snapshot, candidate ID, block and exact quote to resolve a finding.
Repeated quotes or ambiguous mappings require reconciliation. Index a new
edition after human edits.

Reviewer's `verdict` describes the stated fidelity coverage. `not_assessed`
means no such check ran. `undetermined` means an attempted check could not
settle the question. Neither implies preservation. A `changed` verdict can
describe a legitimate correction and still requires a semantic decision.
`stop` advises only on further review. Never turn findings into automatic edits.

## Decision, delivery and recovery

Writer records each decision against the exact displayed scope, author and
decision artifact. Independently resolve the decision ID to that paper, round,
base, manifest, exact request events, displayed preview and finding actions.
Verify that `request_ids` match the requests reached
through parents. Record an action for each linked finding by review message
and candidate ID. Keep declined findings, their reasons and recurrence links.
An accepted preview binds the entire candidate digest. For partial approval,
preview the chosen subset anew. Missing checks remain visible. An unresolved
material effect blocks acceptance. A review pass cannot accept a candidate.

Desk tracks document and reply separately. Give each intended action a stable
`delivery_id`, opaque destination `target_id` and `content_sha256` (candidate
manifest for documents, exact reply bytes for mail). Start at `pending` with
no `previous`. Each update names the last delivery event in `previous` and
retains the same disposition, action, target and content. Reject forks. A
retry after confirmed failure starts a new pending delivery ID. A verified
action is terminal. Only a separate
authorization for that action and target permits an attempt. A document write
needs an accepted candidate. A reply may explain an unchanged decision.
Record `verified` only after reading back the actual document revision or sent
message ID with a receipt. Retain `failed` or `unknown` when appropriate.
Reconcile uncertain results before retrying. Core writes are outside this flow.

If a human edits the base, a claim changes or a lock is withdrawn, retain
the bytes and history. List affected bindings, reconcile the human edit,
freeze a new round and revalidate the affected work. A new round can refer
to earlier requests via their history, never reuse a stale approval implicitly.
Store private records outside public repos and shared manuscript folders.
Only the fictional example belongs here.
