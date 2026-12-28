# RKA Writer

RKA Writer is a researcher-controlled writing workbench that helps authors
converge from a research question to a coherent paper. Discussion stays centered
on the paper; a versioned Authoring Graph preserves the meaning, evidence and
decisions behind it. Agents realize one approved sentence intent at a time.

> **Local pilot.** Use the [Research Workbench](docs/research-workbench.md)
> to develop a paper before drafting. For an existing manuscript, use the
> [V0 revision workflow with Proposal Desk 0.2](docs/v0-quickstart.md).
> Both paths preserve researcher decisions. The writing runtime is still pending.

### Start from a research question or an existing passage

Run the [local launcher](scripts/start-workbench.command) after
[Python setup](docs/research-workbench.md#start-locally). Open the printed
address and choose **Try the example** or **New paper**. The editable planning
views can read a local Core project. A single record connects selected journal and claim snapshots,
the publication claim, a reader's question, the outline, paragraph contracts
and sentence intents. Compare a proposed change with a frozen version before
deciding which work to revisit. A technical decision can cover a claim alone.
No wording is implied. The [offline argument map](docs/v0-argument-map.md)
remains available as a read-only report.

To revisit a disputed claim, [link the researcher's decision](docs/research-workbench.md#review-one-claim)
and specify what it changes here. The preview groups related sentences by
paragraph. Try the edit on a new alternative and open **History → Change
report** to check which items, source records and protected exhibits stayed
intact. The main plan remains available for comparison.

For an existing passage, the [revision inventory](docs/v0-argument-map.md#inspect-an-existing-passage)
shows where a term is introduced, which example supplies a later inference and
which figures and decisions matter. An offline [example](scripts/argument_walkthrough.py)
shows how a collaborator's suggestion changes a paragraph contract while a
different suggestion leaves the research claim intact.

When shortening a passage, [compare it against an earlier reading draft](docs/v0-checks.md#compare-a-selected-reading-round)
as well as the current base. This can expose a definition removed several
edits ago, even when today's edit leaves that sentence untouched.

## Product boundary

The researcher owns scientific meaning and semantic convergence. Writer owns
retrieval, authoring-state management, dependency tracking, decision support,
and bounded language realization.

Writer is built around five invariants:

1. **Question before retrieval; story commitment after evidence review.**
2. **No agent manuscript prose before semantic admission.**
3. **One sentence of output, paper and paragraph awareness.**
4. **Concepts early; exact terms locked before realization.**
5. **Upstream changes trigger impact review, never silent rewriting.**

Two additional product boundaries govern execution and language calibration:

6. **Subscription hosts execute; Writer never owns an API billing path.**
7. **Style is researcher-approved structure, not source-text imitation.**

[RKA Core](https://github.com/rka-project/rka-core) remains authoritative for
research records, claims, evidence, and provenance. Writer owns how approved
research meaning is organized and expressed in a manuscript. Writer never
imports Core internals or opens Core storage directly.

## Architecture at a glance

The graph separates research truth, authoring truth, and document truth.
Researcher decisions govern semantic admission throughout the writing process,
while upstream changes identify dependencies needing review without silently
rewriting accepted text. This is a dependency map, not a mandatory linear wizard.

```mermaid
flowchart LR
    subgraph Core["RKA Core · Research Truth"]
        K["Claims + Scope Versions"]
        E["Experiments + Observations + Locators"]
        L["Literature + Decisions + Research Map"]
    end

    subgraph Writer["RKA Writer · Authoring Truth"]
        Q["Paper Question / Thesis Kernel"]
        C["Publication Claim Portfolio"]
        P["Selected Evidence Uses + Warrants"]
        N["Narrative Branch / Paper Spine"]
        O["Section & Paragraph Outline"]
        PC["Paragraph Contract"]
        SI["Sentence Intents"]
        S["Author Style Profile<br/>term · prose · tone"]
        T["Term Lock"]
        R["Sentence Realizations"]
    end

    subgraph Files["Document Truth"]
        M["Accepted LaTeX / Markdown"]
        G["Git / PDF / Overleaf Sync"]
    end

    K --> P
    E --> P
    L --> Q
    L --> P
    Q --> C --> P --> N --> O --> PC --> SI --> T --> R --> M --> G
    S --> T
    S --> R

    H["Researcher decisions<br/>select · revise · approve · lock"]
    H -.-> Q
    H -.-> C
    H -.-> P
    H -.-> N
    H -.-> O
    H -.-> PC
    H -.-> SI
    H -.-> S
    H -.-> T
    H -.-> R

    X["Upstream version change"] --> I["Impact analysis<br/>block invalid or uncertain dependents; never auto-rewrite"]
    I -.-> C
    I -.-> P
    I -.-> N
    I -.-> O
    I -.-> PC
    I -.-> SI
    I -.-> R
```

Model assistance is supplied only by an authenticated Codex or Claude Code
subscription host. Writer has no provider API key, direct model API, metered
fallback, or cross-provider model selector.

Authentication alone is not enough: included-only billing and actual host
context/tool/file isolation must also be established. No adapter is qualified
by the current design documents.

## Intended authoring experience

Use argument, structure and writing views of the same paper. Discuss one
meaningful question; approve an exact displayed bundle of coupled changes;
review sentence candidates in context. Fine-grained storage does not require
one approval click per object. Human notes and direct edits are preserved.

Style can start from selected examples or direct preferences, then be calibrated
on the same admitted meaning. Accepting an edit does not silently teach a global
rule. Requested whole-paper review is read-only and advisory.

The graph can enforce version and authority boundaries. It cannot prove that
evidence entails a claim or that a paper reads well. Those require separate
scientific and author/reader assessment.

### Current design refinement

The design covers four recurring decisions in a manuscript revision.

| Decision | Proposed interaction | Boundary |
|---|---|---|
| [Select and maintain a term](docs/design/language-and-revision-protocol.md#term-locks-across-revisions) | Compare definitions and examples before locking a label. Check new names for the same concept after edits. | Keep distinct concepts separate. A changed meaning returns to claim and evidence review. |
| Review expression | Point to the exact passage, its contract and the reader's difficulty | No AI-word blacklist; necessary hedges and valid repetition may need no change |
| [Repair a problem](docs/design/writer-framework-synthesis.md#revising-an-existing-paper) | Name the defect, choose the smallest sufficient fix and show any change in meaning | Permission to clarify a caption leaves the agreed figure design in place |
| [Shorten a draft](docs/rfcs/0005-explanation-before-compression.md) | First establish what the reader needs to understand. Review cuts against the current draft and the author's reading version | Stable wording or a clean check alone cannot establish comprehension |

These refinements keep the researcher in the scientific, reader-path and
expression loops. A bounded subset now has supplied-text W0 interactions:
concept review/locking, explicit advisory profiles, a no-change case, and a
scope-restoring repair with a semantic delta. General language analysis,
literature-based term selection and style extraction remain unimplemented.

## Start here

For an existing manuscript, start with the [system diagrams](docs/architecture/revision-handoff.md),
[revision ownership](docs/rfcs/0004-revision-handoff.md)
and the [proposed file exchange](docs/contracts/revision-handoff-v1/README.md).
The [offline CLI](docs/v0-quickstart.md) connects the local tools for a
single managed passage. The broader handoff format remains provisional.

A disposable [W0 clickable prototype](prototypes/w0/README.md) now exercises
the workflow with explicitly synthetic, supplied text. Run it locally without
model or Core connections. The English, Console-aligned mock includes scope and
evidence-use choices, proposed terms, author-customized term/prose/tone profiles,
and exact-version review/repair exercises. It is not a production UI or evidence of a completed
researcher walkthrough. Prepare real materials using the
[case intake](docs/evaluation/w0-case-intake.md).

For the consolidated design, start with the
[researcher-decision framework](docs/design/writer-framework-synthesis.md).
The [language and revision protocol](docs/design/language-and-revision-protocol.md)
details term selection, grounded expression review and change accounting.
These remain proposed production protocols; the mock exercises only explicitly
documented fixtures, not general semantic or model-backed runtime capabilities.

The [October 18 Humanizer assessment](docs/research/2026-10-18-humanizer-review.md)
adds grounded review prompts and two offline regression families: quantitative
bound loss and invented implementation/complexity. These are annotated W0
contract checks, not an installed humanizing skill or a semantic detector.
The [Review practice walkthrough](prototypes/w0/README.md#review-practice-h1--h2)
now exposes these supplied cases in the same English Console-aligned Workbench:
inspect, revise, preview and confirm one local practice version. Exercises and
their storage remain separate from the paper. See the
[Workbench design review](docs/evaluation/2026-10-19-workbench-review.md).

| Document | Purpose |
|---|---|
| [Status](STATUS.md) | Current phase, accepted decisions, and immediate gate |
| [Research Workbench](docs/research-workbench.md) | Local planning, evidence, discussion, pivots and technical review |
| [Roadmap](ROADMAP.md) | V0, paused W0 work and W1–W5 exit criteria |
| [ADR 0009](docs/adr/0009-revision-first.md) | V0 revision workflow and Sentence Intent remapping |
| [Vision](docs/vision.md) | Product problem, user, goals, and non-goals |
| [Principles](docs/principles.md) | Product invariants and researcher-control rules |
| [Design refinement](docs/adr/0008-paper-centered-incremental-commitment.md) | Accepted principles versus implementation hypotheses |
| [RFC 0001](docs/rfcs/0001-authoring-ir-and-convergence-protocol.md) | Proposed Authoring IR and convergence protocol |
| [RFC 0002](docs/rfcs/0002-subscription-host-and-paper-studio.md) | Proposed subscription-host and Paper Studio interaction |
| [RFC 0003](docs/rfcs/0003-researcher-owned-style-profile.md) | Proposed researcher-owned term, prose, and tone profile |
| [RFC 0004](docs/rfcs/0004-revision-handoff.md) | Ownership and shared revision messages across Desk, Writer, Suite, Reviewer and Core |
| [RFC 0005](docs/rfcs/0005-explanation-before-compression.md) | Preserve explanations through multiple rounds of shortening, with [paired review cases](docs/evaluation/explanation-review.md) |
| [Architecture](docs/architecture/authoring-graph.md) | Current consolidated authoring-graph view |
| [Framework synthesis](docs/design/writer-framework-synthesis.md) | Scientific, reader-path and expression decisions; minimum validation |
| [Source observations](docs/research/2026-09-14-writing-workflow-observations.md) | Report evidence, corrected interpretation and unvalidated hypotheses |
| [RKA record index](docs/research/writer-rka-index.md) | Current authority, synthesis records and preserved history |
| [Paper Studio](docs/architecture/paper-studio.md) | Semantic-zoom information architecture |
| [Subscription runtime](docs/architecture/subscription-host-runtime.md) | Fail-closed host execution boundary |
| [Style profile](docs/architecture/style-profile.md) | Sample-to-rule language-calibration boundary |
| [W1 evaluation](docs/evaluation/w1-acceptance-criteria.md) | First vertical-slice acceptance contract |
| [W0 walkthrough](docs/evaluation/w0-walkthrough.md) | Early author workflow and host-feasibility validation |
| [W1 fixture](docs/evaluation/w1-fixture-spec.md) | Sanitized end-to-end scenario and expected transitions |
| [Contributing](CONTRIBUTING.md) | RFC, ADR, issue, and implementation workflow |

## What is preserved

- The complete Writer 0.2 plugin distribution is frozen at local tag
  `writer-skill-v0.2.0` and remains the W5 comparison baseline.
- The verified legacy Core bundle importer remains under
  [`legacy/core-import-v1`](legacy/core-import-v1/README.md).
- The previous platform design is retained as
  [design history](docs/history/platform-design-v0.md).
- The isolated academic Reviewer suite has been separated from the active
  Writer product. Its old integration contract remains
  [historical context](docs/history/reviewer-integration-v0.md).

## Current implementation rule

Start with the V0 workspace, revision record, deterministic `check` command and
agent protocol. Use one line of style guidance. V0 makes no model calls and
needs no UI. The optional Research Workbench uses this same local state
for exploration. Assess it separately from the manuscript revision path.
The W0 synthetic walkthrough and host probes are paused. W1 still requires
separate authorization and a qualified host.

Do not add a general editor, autonomous drafting agents, broad generation,
provider API path or production schemas during V0. RFCs remain
Provisional. Repository checks and a merged design PR do not establish user
benefit, semantic accuracy or host conformance.

## Repository process

Large design changes begin as RFCs. Accepted architectural decisions are
recorded as focused ADRs. GitHub issues and pull requests track work in flight;
the roadmap records durable sequencing and exit gates.

This repository is licensed under the [MIT License](LICENSE).
