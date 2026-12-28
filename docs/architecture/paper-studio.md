# Paper Studio

Paper Studio keeps the paper central and projects the same authoring state
through argument, structure and writing views. Contextual conversation supports
thinking; explicit reviewed commitments authorize state changes.

## Local research planning

The [Research Workbench](../research-workbench.md) implements the planning
subset on a single machine. It presents editable argument, outline, evidence,
discussion and narrative views backed by the same per-paper V0 workspace.
The browser submits typed changes for preview. The server checks the base
version, declared links and source bytes again at save time. A separate
technical review records decisions for selected items. There is no host
execution or shared-document access.

The [claim review](../research-workbench.md#review-one-claim) follows one
research question into the author's working interpretation and the passages
that use it. Keep the original words, the condition the author applies here
and the empirical basis separately visible. An author can start from a
source or work back from a sentence. A missing date stays unknown. A later
record can guide a revision without establishing what an earlier draft said.
The preview and the saved report use the same dependency calculation.

## First layout hypothesis

The [V0 argument map](../v0-argument-map.md) is an offline report that
lets the researcher inspect one record from several perspectives. Use it
to test navigation and the cost of finding a decision. The full writing
interface and host execution described below remain design proposals.

```text
Paper / section / paragraph location          Execution status (details on demand)
[ Argument | Structure | Writing ]

Document or outline                          Contextual discussion
Current paragraph in its surrounding paper   Current question and alternatives
                                             Preview coupled changes / approve

Evidence · impact · trace · style: expand when relevant
```

This is a mockup candidate, not a fixed three-pane architecture. Graph rows,
hashes and receipts are inspection detail. The author can change focus without
losing context; blocked production explains its prerequisites.

## Views

- **Argument:** question, claims, evidence/warrants, uncertainty and alternatives.
- **Structure:** Paper Spine, section tasks and paragraph allocation.
- **Writing:** manuscript, current intent, terms and candidate expressions.

The author can approve a displayed paragraph-purpose/intent bundle rather
than approving every storage node separately. Acceptance of prose remains
one intent at a time. Discussion, navigation and silence cannot create approval.

Requested full-paper review is read-only and isolated. Selected anchored
findings can enter the decision queue without automatically editing text.
Direct human edits are preserved and reconciled with the graph.

## Proposed term and expression interactions

Keep these interactions attached to the selected concept, paragraph or sentence
rather than introducing a required standalone Style Lab:

- **Term selection:** show the meaningful contrast between candidate labels,
  with definitions, source examples and affected uses. Let the researcher
  select, revise or defer before a Term Lock.
- **Terminology after an edit.** Group possible aliases by concept. Show the
  definition next to the affected passage and caption, with links to the
  exact occurrences. Let the author keep a distinction, use the approved
  label locally or propose a scoped variant. Show which assets were unavailable.
- **Expression issue:** highlight the passage and explain the concrete reader
  consequence against its intent/evidence/term contract. Offer discussion,
  dismissal or a selected bounded repair; do not apply criticism automatically.
- **Repair preview:** distinguish unchanged research records from corrected
  expressed meaning, show protected scope and require current base versions.
  For example, show the original diagram beside the caption diff and name
  the preserved panel order. Flag any unexpected change in the rendered
  figure. Keep a proposed redesign separate so the author can accept a
  clarification alone. Preserve no-change outcomes and newer direct edits.

Conceptual and evidential problems lead back to argument/structure discussion.
Personal preferences can remain local; accepting a repair does not approve a
global style rule. These are proposed interactions, not capabilities already
present in the supplied-text mock. The
[language protocol](../design/language-and-revision-protocol.md) defines their
logical contracts; the [paired cases](../evaluation/w0-language-and-convergence-cases.md)
test comprehension, false alarms and effort before UI commitments are frozen.

Validate this interaction with the
[walkthrough](../evaluation/w0-walkthrough.md) before choosing a UI framework or
freezing layout. The detailed proposal is
[RFC 0002](../rfcs/0002-subscription-host-and-paper-studio.md).
