# RKA Writer Status

- Phase: V0 — Revision state and deterministic checks (ADR 0009 accepted)
- Product status: [Local Research Workbench](docs/research-workbench.md) and [V0 offline revision pilot](docs/v0-quickstart.md). W1 authoring remains deferred.
- Decision owner: Chenglong Fu
- Last reviewed: 2026-12-28 (Phase 1 scoped changes, read-only sources and historical checks)
- PI directives for V0: `jrn_01MAAH2BSX9FCYJGV4SK4E3130`, `jrn_01MAAH2G3ZEQ80G52M7EKW4CN0`, `jrn_01MAAH2JEYX2WG92PFKY1H8J61`, `jrn_01MAAH2ME0BJJW249HZC2GSDBS`
- Governing RKA decision: `dec_01M1MZZXK74SNS0ZNMHE47QJPB`
- Runtime boundary: `dec_01M1PKYTMA70XG0EVZPD7QSM2S`
- Current UI direction: `dec_01M1PY0THCZN1V9Y3VEF9W02M7` (supersedes UI-1)
- Current style direction: `dec_01M1PY0X8EG51QGGQC9X9YAZ75` (supersedes STYLE-1)
- Validation refinement: `dec_01M1PY125H61RR3GXB0KWV571W`
- Legacy baseline: `writer-skill-v0.2.0`

## Accepted principles versus unvalidated proposals

[ADR 0008](docs/adr/0008-paper-centered-incremental-commitment.md) preserves the
foundational authority and generation boundaries while superseding the fixed
UI and rules-only style commitments in ADR 0006/0007.

The PI directed V0 to come first. [ADR 0009](docs/adr/0009-revision-first.md)
was accepted by the PI. It preserves sentence admission,
records every merge and split, and reserves separate remap decisions for
changes of meaning. V0 keeps one line of style guidance. Paper Studio and
RFC 0003 calibration are deferred.

Accepted: researcher-owned meaning, Core/Writer separation, explicit approvals,
sentence-level agent generation, exact historical lineage, no silent rewrite,
subscription-included-only execution, paper-centered views and early learning.

Provisional: exact layout, approval bundle size, paper-capsule representation,
dependency granularity, storage, style onboarding, optional example contexts,
host protocol and billing/isolation enforcement mechanisms. RFCs 0001–0005 remain
Provisional. Approval of this documentation does not approve every technical
choice or qualify an adapter.

PI decision `dec_01MAJ8P6582SRTF0E7GW3AS15M` prioritizes an adequately
explained reading draft before page fitting. [RFC 0005](docs/rfcs/0005-explanation-before-compression.md)
proposes a manual review against that version and the current base.
The [optional V0 comparison](docs/v0-checks.md#compare-a-selected-reading-round)
shows the two sets of sentence changes and identifies other changed packet
files. The author still selects the reading reference and judges the result.
The [fictional checker exercise](docs/evaluation/explanation-review.md)
demonstrates a limit of literal checks. No automatic explanation assessment
or improvement in reader understanding has been established.

PI directive `jrn_01MAJFFDSPWS4TKY1HDRW9XHPC` calls for
[minimal necessary edits](docs/design/writer-framework-synthesis.md#revising-an-existing-paper).
The proposed review checks what stayed fixed, including agreed visual
relationships. The offline checker cannot assess figure layout or decide
whether an edit was necessary.

The [September 14 synthesis](docs/design/writer-framework-synthesis.md) adds
proposed term-selection, grounded-review and revision-accounting protocols.
PI scope record `jrn_01M2GMBXSFMASNFEYK9F1H866B` authorizes organized local RKA
records and repository design-document updates, without a commit. It does not
ratify each proposal or authorize implementation. See the
[record index](docs/research/writer-rka-index.md) for evidence and history.

The [October 18 refinement](docs/research/2026-10-18-humanizer-review.md) adapts
Humanizer patterns into grounded expression review and adds H1/H2 offline
regressions under PI scope `jrn_01M580RKGCSMZW2K528QT4PHW7`. No external skill is
installed. The deterministic probe consumes manually supplied semantic atoms;
it does not assess arbitrary prose. The October 19 follow-up connects exact
supplied cases to a separate **Review practice** area under PI scope
`jrn_01M58AM4YFGGKJNZFEE4R0HQSA`. It does not write paper state. The
[design review](docs/evaluation/2026-10-19-workbench-review.md) records observed
interactions and remaining limits. Production and human-validation gates remain open.

## Evidence and open gates

The [offline argument map](docs/v0-argument-map.md) can begin with a question.
Authors can inspect unfinished work, freeze selected technical decisions,
review individual supplied sentences and assemble local Markdown. A separate
inventory indexes an existing annotated passage. The English HTML report
works offline and is read-only. The separate [Research Workbench](docs/research-workbench.md)
edits a private planning record and can read selected Core records on demand.
Its snapshots document what Core returned at retrieval time. A change in
Core calls for another review. There is no Core write-back.

The local Workbench covers research questions, publication claims, evidence
uses, narratives, outlines, paragraph contracts, sentence intents, terms and
discussion. English and Chinese queries follow declared links. An external
suggestion can enter as a proposal after the author copies context to a
separate session. Host execution and generation remain outside Phase 1.

The [claim review](docs/research-workbench.md#review-one-claim) separates
original source text, guidance for this use and evidence. The preview
distinguishes direct edits from passages to reread. A saved alternative has
its own report. A researcher can retain an item, request an explanation or
route feedback to a technical question without editing the manuscript.

Two private reconstructions exercised the current code on copied material.
One edit reached four of 56 sentence intents across two paragraphs. In a
second project, independent choices reached five and three locations in a
58-unit reading plan. These are checks against manually supplied links.
The tests also reproduced a switch of the file selected by a figure while
the original artwork remained in place. No automatic discovery of meaning,
rendering equivalence or researcher time savings follows from these results.

The fictional exercise links two Desk requests to the plan. The final
comparison changes one of four supplied sentences and preserves the drawing.
This exercises the local controls. It supplies no evidence of writing quality,
time saved by researchers, real-world model behavior or host qualification.

| Item | Current evidence | Gate |
|---|---|---|
| PI direction and revision authorization | Recorded with verbatim attribution in RKA | Accepted direction |
| V0 revision checks | Single-file checker, bounded record and local ledger. [Offline observations](docs/v0-quickstart.md#what-has-been-checked) include a partial historical replay. | Full history evaluation and prospective author use remain open |
| Research Workbench | [Browser walkthrough](scripts/workbench_smoke.mjs) across a restart and [contract tests](tests/test_workbench.py). Local project reads also exercised with Core. | Observe a researcher making a real pivot. Verify that another reader can recover the rationale. |
| Cross-project revisions | PI assigned [responsibilities](docs/rfcs/0004-revision-handoff.md) in `dec_01MAAQ08TKJN65JH90GP6F18RB` | [Proposed exchange](docs/contracts/revision-handoff-v1/README.md) exercised with Desk 0.2, Suite and Reviewer offline. No model or remote writes |
| Repository rebaseline and preserved legacy | Existing Git history and compatibility tests | Available baseline |
| W0 walkthrough | Script, case-intake template and local clickable mock exist | Not run with a researcher |
| W0 prototype | English Console-aligned mock now includes question/scope and evidence-use decisions, terminology review, scoped profiles, and fixed-case review/repair; see verification record | Not a production runtime or W0 exit |
| W1 paper/paragraph scenario | Explicit synthetic design fixture | Not an executed runtime |
| Codex official interfaces | Documented candidate capabilities | Installed auth/billing/isolation probe not completed |
| Claude host | Policy source identified | Not qualified; not required for W1 |
| Style calibration | Supplied same-intent candidates and explicit customizable advisory profiles; optional author-supplied sample/interpretation | No extraction or automatic learning; benefit and burden unmeasured |
| Language and convergence protocol | Bounded term-lock, no-change, qualifier-repair and upstream-routing fixtures implemented and engineering-checked | General protocol and researcher outcomes remain unvalidated |
| Humanizer review adaptation | E1–E7 prompts; H1/H2 supplied review/revise/confirm exercises, separate history/storage and annotated contract checks | No arbitrary-text analysis, model semantic detection or human preference result |
| Structural repository checks | Testable links/ADR lifecycle/legacy integrity | Not semantic or usability evidence |

## Next bounded work

Have a researcher try a single disputed claim in the Research Workbench. Fork the argument,
move one paragraph and change a claim on the alternative. Record which
dependencies the researcher expected to move and compare that list with the
preview. Check whether the explanation, remaining questions and decision can
be recovered after reopening the paper. Keep the shared manuscript untouched.

Use the [V0 pilot](docs/v0-quickstart.md) on one consented passage. Record
author effort, missed changes and false alarms separately from offline tests.

### Paused W0 walkthrough and host probes

1. Try the [local clickable prototype](prototypes/w0/README.md), select a real
   case using the [intake](docs/evaluation/w0-case-intake.md), then run the
   [paper-centered walkthrough](docs/evaluation/w0-walkthrough.md) with consented
   author observations. See [prototype verification](docs/evaluation/w0-prototype-verification.md)
   for the separate engineering checks.
   Include a manageable subset of the
   [language and convergence cases](docs/evaluation/w0-language-and-convergence-cases.md),
   especially valid no-change outcomes and scope-restoring repairs.
   The separate **Review practice** entry is available now for H1/H2. Its local
   confirmations do not count as a completed researcher evaluation.
2. Inspect an installed host read-only. Record unknown billing/isolation
   properties separately; do not run inference to discover whether it bills.
3. Revise the minimal contracts from those observations.
4. Explicitly authorize the bounded W1 implementation only after its gates pass.

Workflow experiments can proceed while host feasibility is unresolved.
See [Roadmap](ROADMAP.md) for stage exits.

## Not implemented or authorized by a design merge

No production UI/database/adapter, automatic paragraph drafting, autonomous
Core write-back, API/paid-credit/local-model fallback, broad editor, second-host
parity or public deployment. Hugging Face is outside this task.

The protected full researcher design source remains local, ignored and
untracked. Historical ADRs and legacy assets remain recoverable.
