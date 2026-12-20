# RFC 0004: Share revision work without duplicating author decisions

- Status: Provisional
- Owner: Chenglong Fu
- Start date: 2026-12-20
- Tracking issue: none opened. Related work is tracked in [Reviewer #11](https://github.com/rka-project/review-academic-writing/issues/11) and [Core #284](https://github.com/rka-project/rka-core/issues/284).
- Supersedes: none
- Related ADRs: [0002](../adr/0002-dependency-staleness-and-no-silent-regeneration.md), [0003](../adr/0003-researcher-decision-and-sentence-admission.md), [0004](../adr/0004-rka-core-read-and-writeback-boundary.md), [0005](../adr/0005-subscription-hosted-inference-only.md), [0008](../adr/0008-paper-centered-incremental-commitment.md), [0009](../adr/0009-revision-first.md)
- PI direction: `jrn_01MAAPZ8DD54P8KC9HG8DBGB23` and `dec_01MAAQ08TKJN65JH90GP6F18RB` cover the division of work. The message format below is proposed.

## Summary

One researcher can move between clients and still answer three questions.
Who asked for this change? Which meaning did the author approve? What text
actually reached the document? Use small, version-bound files to connect
existing tools. Keep the decisions with their owners.

## Motivation

A request to shorten a paragraph may recur in a meeting, email and margin
comment. A file hash can detect a newer draft. It cannot tell us whether the
request was resolved, whether an edit turns a plan into a result, or whether a
collaborator has already made the change. Three independent copies of an
approval can disagree after just one direct edit.

## Goals

Preserve scientific meaning, let each tool operate independently, minimize
repeat decisions, and make a no-change outcome as easy to record as an edit.
Keep the work reviewable from files after a handoff or interruption.

## Non-goals

No shared service, second research graph, new model gateway, mandatory full
review or automatic publication. This RFC defines a file interface for a
managed revision. Standalone use and the existing tools' native formats continue.
Writer V0 makes no model calls.

## Researcher workflow

Suppose two readers ask for a shorter description of a planned comparison.
Desk groups both sources. The author has already approved the intended
comparison in one setting. Writer checks that exact intent and scope. The
Suite previews a shorter sentence against the current file. The author sees
the diff in context. If it now says the comparison succeeded, Writer routes
that new assertion back to the author and the evidence. A local fix that
preserves meaning does not reopen the research plan. If a collaborator already
shortened the sentence, record no change and point to the existing text.

## Proposal

| Owner | Maintains | May consume from others |
|---|---|---|
| Proposal Desk | Request identity, source occurrences, owner, clarification, resolution, reopening, delivery evidence | Writer decisions and actual document revisions |
| RKA Writer | Per-paper meaning, scope and selected evidence uses, intent lineage, terms, locks, impact, admission, author disposition and one logical review ledger | Requests, Core bindings, previews, independent reviews and observed document changes |
| Fu Research Suite | Domain guidance, native edit plans, local candidates, diffs, deterministic checks, change reports and receipts | Read-only Writer projections and supplied candidate wording |
| review-academic-writing | Reader observations, diagnosis, independent fidelity verdicts and advisory review history | A clean reader edition or a separate, bounded comparison packet |
| RKA Core | Research evidence, scope versions, provenance and durable research decisions | Explicitly confirmed research updates through public interfaces |
| MinuteShelf, mail and comments | Source occurrences with stable locators where available | No manuscript approval authority |
| Git or Overleaf | Actual manuscript bytes and revisions | Separately authorized document changes |

The [v1 handoff](../contracts/revision-handoff-v1/README.md) specifies message
ownership, examples, failure handling and reuse of native formats. Bind the
workflow to a paper explicitly. Connected tools use Writer's exact approvals
and one admitted intent per sentence. A Suite section target cannot widen
that permission. Its IR and Desk's temporary basis become read-only projections.
If the binding fails, preserve existing human edits and stop only the affected
operation. Never silently fall back to standalone drafting.

Writer holds the per-paper ledger. Reviewer owns the finding and its evidence.
Writer links a finding to the author's disposition, changed text and any
later revalidation. Desk links requests to those records and tracks replies.
A request can map to several findings or edits. Several requests can share a
single disposition. Stopping further review, accepting wording, updating a
document and sending a reply are independent events.

## Alternatives

Duplicating preview code makes conflict handling diverge between clients.
Running a complete review on each edit creates additional work and exposes
more text than a scoped review needs. A central orchestration service would
require synchronized releases before the file exchange has proved useful.

## Risks and mitigations

Check raw source for private intent comments and give independent readers
only the visible edition. Keep the mapping local. A clean lint result can miss
a changed proposition. Check the raw report, the reader verdict and the
researcher's decision separately. After a pivot, rebuild the small current
record and keep historical receipts outside it. Record time-pressure bypasses
as unresolved debt. Verify whether a researcher can recover in about an hour.

## Acceptance evidence

Replay a frozen example through the existing preview tool. Exercise stale
sources, a misleading revision, duplicate or inverted feedback, an unresolved
question, a direct human edit, an intent remap and a no-change decision.
Show that an unapproved candidate cannot turn into an applied edit or sent
message. Then back-test on private history and observe one real use. Measure
author time, missed drift, unnecessary interruptions and reopened decisions.
Format tests alone establish none of these outcomes.

## Unresolved questions

Which mappings survive real LaTeX macros and concurrent human edits? Which
review signals justify stopping across rounds? Can a reader reliably recover
the intended reasoning without seeing the annotations? These require trials.

## Future possibilities

Use the trials to decide whether a shared library or automatic connector is
worth maintaining. Keep independent model review outside the Writer V0 process.

## History

- 2026-12-20 — Proposed the first exchange profile for existing manuscripts.
