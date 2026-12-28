# RKA Writer Roadmap

This is the detailed Writer track. Core and Hugging Face access work are
independent. Milestones express learning and delivery gates, not a promise that
more documentation proves the product works.

```mermaid
flowchart LR
    V0["V0<br/>check manuscript revisions"] --> W1["W1<br/>one paragraph in a paper"]
    V0 --> P["Phase 1<br/>local research planning"]
    P -.-> W1
    W0["W0 paused<br/>synthetic walkthrough and host probes"] -.-> W1
    W1 --> W2["W2<br/>repeatable convergence"]
    W2 --> W3["W3<br/>document integration"]
    W3 --> W4["W4<br/>richer quality and review"]
    W4 --> W5["W5<br/>comparative evaluation"]
    H["Researcher walkthroughs and reader checks"] -.-> W0
    H -.-> V0
    H -.-> P
    H -.-> W1
    H -.-> W2
    H -.-> W3
```

## Phase 1 — Research Workbench

The [local planning pilot](docs/research-workbench.md) reuses the V0
workspace and decision ledger. Authors may start with a Core question,
evidence or a tentative explanation, keep several narrative alternatives,
and confirm selected technical choices before drafting. The full Paper Studio
and host execution remain separate work.

| Checkpoint | How to test it |
|---|---|
| Work before prose | Follow a journal through a scoped claim to the paragraph purpose and sentence function. Leave unknowns visible. |
| Change direction | Compare two narratives, preserve independent changes, and resolve conflicting choices explicitly. Check the unchanged sources and drawings. |
| Resume after discussion | Reopen a paper after restart and recover who proposed a change, what the change affects and which claims are still open. |
| Detect upstream changes | Change a fictional source. Verify that the affected decision needs review while unrelated material remains available. |
| Check a decision in context | Identify the document, decision and pending work by date. Inspect the original words, the current status of their source and the scope the author assigned to this claim. |
| Limit a revision | Preview dependent passages, save as a separate alternative and reopen the change report. Check one untouched neighbor, one explicit prerequisite and the actual file selected by a protected figure. |

Local engineering checks and two private historical reconstructions exercise
parts of these paths. The remaining evaluation is
an author-led pivot with real material. Record time, missing explanations,
false alarms and unintended changes. The writing runtime and later revision
integration still need their own decisions and evidence.

## V0 — Check manuscript revisions

Start with [ADR 0009](docs/adr/0009-revision-first.md). Deliver a per-paper
workspace, a record of what edits must preserve, a deterministic `check`
command for a version or diff, and an agent protocol. Keep Sentence Intents in
adjacent source comments and style guidance to one line. V0 makes no model
calls. Defer the Paper Studio UI and RFC 0003 calibration.

The [offline pilot](docs/v0-quickstart.md) supports one annotated passage.
The [planning exercise](docs/v0-argument-map.md) tests the same record before
prose. Measure how much the researcher needs to read and decide per pivot.
Test whether another author can recover the disputed claim and its evidence
without reconstructing a conversation. Count unaffected sentences and drawings
changed, old explanations lost, unnecessary holds and cases where a retained
sentence should actually have been reopened.

Use one small project to compare a baseline and a Writer-assisted revision
from the same inputs. Record author time and independent reader answers
separately. An improvement in one does not establish an improvement in the other.
Validate V0 against private revision history, then in one real use.
Include a shortening request in the trial. Use the
[explanation cases](docs/evaluation/explanation-review.md) to compare
adjacent-only review with an additional reading-version comparison. Record
missed losses, valid cuts challenged, reader answers and author effort before
deciding whether to automate any part of the review.

## W0 — Validate the workflow and execution boundary (paused)

Keep the accepted authority, sentence-admission, no-silent-rewrite and
subscription-included-only principles. Do not freeze all artifact schemas,
panel positions or style rules yet.

The synthetic walkthrough and host feasibility probes are paused. Neither
blocks V0. Both investigations remain on the roadmap.

- **Author workflow:** use a real-project-derived sanitized paper scaffold and
  the [walkthrough](docs/evaluation/w0-walkthrough.md) to test a meaningful
  discussion, an exact approval bundle, a paragraph plan, a changed belief,
  style calibration, an external edit and recovery. Static/mock interactions
  use supplied text and no unapproved prose generation.
  Select a small subset of [language and convergence cases](docs/evaluation/w0-language-and-convergence-cases.md)
  to test term distinctions, grounded issues, necessary qualifications and
  justified no-change outcomes. Record false alarms as well as detected defects.
- **Host feasibility:** begin with read-only official capability inspection;
  separately establish auth, no extra paid usage, actual context/tool/file
  isolation and structured result handling. Do not consume inference merely
  to test whether paid fallback happens. Unknown support is a failed gate,
  not permission to weaken the boundary.

Exit: record the walkthrough observations, unresolved problems, a usable minimal
contract, sanitized host evidence and explicit authorization of the bounded W1
implementation. Accept only the RFC subset supported by these results; leave
remaining details Provisional. A merged design PR or fake-host test does not
complete W0. Workflow experiments can continue if the real host gate is blocked.

## W1 — One traceable paragraph within a paper

Use a compact approved question/claim portfolio, selected evidence, Paper Spine,
section outline and paragraph allocation. Complete one paragraph's contract,
intent plan, minimal style profile, term locks and one-at-a-time realizations.

The first slice includes:

- an exact approval bundle without duplicate confirmations;
- compact full-paper plus detailed paragraph context;
- one host that has passed all execution gates;
- structural checks, semantic review and author acceptance as distinct layers;
- a reviewable term proposal before lock, anchored expression findings, and
  a change report distinguishing canonical claims from expressed meaning;
- one upstream evidence withdrawal and one claim-scope revision;
- one non-blocking style preference change;
- a human direct edit, conflict-safe reconciliation and cold-start recovery;
- researcher effort and reader-comprehension observations.

Exit: pass [W1 criteria](docs/evaluation/w1-acceptance-criteria.md), retain
evidence of failures as well as successes, and decide which contracts are stable
enough for W2. A synthetic expected-result file alone is not a passed runtime.

## W2 — Repeatable paper-centered convergence

Extend to several connected paragraphs and sections, argument/structure/writing
views, understandable impact review, branch comparison and contextual dialogue.
Improve the minimal profile only where author behavior demonstrates need.

Exit: the author can resume, change focus, reopen a justified decision and
recover without accidental broad rewrites or excessive repeated approval.
Do not require a second host, full Style Lab, or sophisticated oscillation
detector to prove the core workflow.

## W3 — Document integration

Expand W1's minimal anchoring and direct-edit reconciliation to robust
Markdown/LaTeX, Git, PDF, multi-file and external-editor workflows. Preserve
external edits and stable mapping across formatting, sentence splits and moves.

Exit: recovery and conflicting edits are safe on representative projects.
Choose integration technology from observed workflow needs, not a W0 mockup.

## W4 — Richer quality and isolated review

Extend the minimum W1 evidence/scope, term and expression checks with broader
numerical, terminology, style-drift, reader-path and optional whole-paper audits.
Basic language-quality review is part of W1; W4 expands its coverage and
automation, not its first introduction. Requested review is
read-only and isolated; findings become selected proposals, never automatic
edits. Second-host support is optional and must pass the same billing/isolation
gates. Neither feature is a prerequisite for a useful first release.

## W5 — Comparative evaluation

Run the [comparison plan](docs/evaluation/baseline-comparison.md) across
representative authors and tasks. Formal comparative evidence is later;
formative human evaluation starts in W0 and continues at every milestone.

Report fidelity, comprehension, voice, effort, recovery, invalidation precision
and justified versus accidental reopening. Report semantic errors rather than
claiming deterministic absence. Enforce no unauthorized accepted-state
mutation, no silent upstream rewrite, no API path and no paid continuation.
