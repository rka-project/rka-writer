# RFC 0005: Preserve explanations across revisions

- Status: Provisional
- Owner: Chenglong Fu
- Start date: 2026-12-23
- Tracking issue: none opened
- Supersedes: none
- Related ADRs: [0003](../adr/0003-researcher-decision-and-sentence-admission.md), [0008](../adr/0008-paper-centered-incremental-commitment.md), [0009](../adr/0009-revision-first.md)
- PI direction: `dec_01MAJ8P6582SRTF0E7GW3AS15M` establishes the priority of explanation over early page fitting. The procedure below is proposed.

## Summary

First write a version the intended reader can follow. Then decide what fits.
For each consequential cut, ask **what could a reader explain at this point
before the change, and where can they learn it now?** Keep the answer available
even when its wording, sentence boundary or location changes.

## Motivation

An author sees a familiar term and mentally supplies its definition. A new
reader may encounter that term for the first time in the sentence that depends
on it. An edit can keep the claim, citation and locked label while making the
argument harder to follow. Repeated small edits can remove every way to
recover a distinction that earlier drafts explained twice.

The [deletion test](../design/language-and-revision-protocol.md) already asks
what understanding a cut would lose. This proposal makes that question
recoverable across rounds, including after a handoff to another editor.

## Goals

- Keep scientific support, the meaning expressed and the reader's ability
  to reconstruct the reasoning separately reviewable.
- Let an author keep a useful parenthesis, example, figure or reminder even
  if it adds no research finding. Allow a shorter version that does the job.
- Surface author choices about scope and losses. Keep routine checks local.

## Non-goals

No global style rule, automatic comprehension score, second ledger or
mandatory annotation of every term. V0 continues to manage one passage
offline. It does not infer reader understanding, render figures or fit pages.
The optional [V0 comparison](../v0-checks.md#compare-a-selected-reading-round)
assembles changes for manual inspection. It introduces no shared schema
changes or new permissions.

## Researcher workflow

Consider a fictional planning study for readers unfamiliar with its metric.

> We rank plans by reach (i.e., the share of districts served).
> A plan serving fewer residents can therefore rank higher.

A request to shorten the passage produces “We rank plans by reach.” All
the words in the second sentence survive. A reader can no longer tell why
serving fewer people might give a higher rank. The author can keep the
definition, rely on a definition already visible earlier, or integrate it
into the sentence. “We rank plans by the share of districts served, which
we call reach.”

If the real problem is that readers cannot picture the contrast, a brief
example can help (e.g., reaching several small districts rather than one
populous district). Verify that the example matches the approved metric.

Show the author one decision in context, including a no-change option.

| In the revision preview | What the author sees |
|---|---|
| Reason for review | The ranking still uses “reach.” The only definition before the comparison was removed. |
| Question at first use | Why can the plan serving fewer people rank higher? |
| Evidence in this edition | The claim remains. The paragraph no longer tells the reader what is counted. |
| Choices | Keep the definition, integrate it into the sentence, or identify an earlier equivalent explanation. |
| Consequence | Keep the current wording if none of the shorter versions explains the ranking. Changing the unit requires a scientific decision. |

## Proposal

### 1. Establish a reading draft

Record the intended audience and the decision or inference the passage
should enable. Start with the part that previously confused a reader, has
been repeatedly cut, or changes the interpretation of a central result.
Leave unrelated passages alone. For a new argument, first show the phenomenon,
then name the concept and generalize. For a known concept, use what this
audience can reasonably be expected to know.

When a reader needs help, use the
[smallest sufficient repair](../design/language-and-revision-protocol.md#choose-the-smallest-sufficient-repair).
Limit the scope of the change while giving the explanation enough room.
Use **i.e.** for an equivalent restatement or precise definition
and **e.g.** for one possible instance. An example alone may leave the rule
ambiguous. Give a causal step, assumption, worked comparison or timeline its
own space when the inference takes several steps. Keep a local reminder when
a new section changes the meaning or audience. The count of parentheses,
sentence length and sample style have no pass threshold.

Record the eventual venue limit as context. During this pass it supplies no
reason to cut an explanation, reject a candidate or ask an agent to shorten
each paragraph. Improve wording whenever it helps understanding. If the
evidence itself is missing, return to the author and evidence before adding
an explanation. Distinguish hypothetical examples from observations.

Before proposing a reading version, check that the reader can identify the
actors, interpret the quantities and follow the inference from what they
have already seen. For an example, ask what was assumed, what happened,
what follows and what remains open. Leave an unresolved question visible
even when the writer finds the sentence fluent.

### 2. Preserve a reference for later cuts

When the author considers a scope sufficiently explained, identify the exact
reading version and audience. Keep an immutable snapshot with its scope,
round, source digest and the visible location of each selected explanation.
Include the rendered figure or caption version when it carries the answer.
For an agreed diagram, identify the relationships to preserve (e.g., panel
order and the meaning of each color).
The caption may need clarification while those relationships stay fixed.
An author can select an existing draft. Do not infer selection from length,
a Git commit, an accepted sentence or the latest preview.

For a private V0 trial, reuse the current files. The following is an
operator convention, with no new machine-readable fields.

| Existing location | Minimal entry for the example |
|---|---|
| `CURRENT.md` | Reading pass. Audience is a general policy reader. When selected, name the baseline round, exact base or candidate identity and section. |
| Paragraph `purpose` in `packet/record.json` | Explain why a higher reach score can accompany a lower headcount. |
| Existing intent `text` | Define reach in districts before the ranking comparison. Identify the dependent comparison intent. |
| Private review and disposition | Record where the revised passage answers the question, what changed, assessed scope, unresolved concerns and the author's reason. |

Keep one line of style guidance. Put a reader need in the paragraph or
intent it serves. Reserve literal locks for genuinely fixed wording.
Use real snapshot identifiers in the trial. For an accepted preview, retain
the frozen base and candidate manifest together. Only an observed document
revision establishes what reached the manuscript. A change to current rules
goes through the [normal round and reconciliation process](../v0-quickstart.md#resume-or-pivot).
Never edit a frozen packet or ledger by hand.

### 3. Review a shorter candidate against two versions

Switch to fitting a limit when the author requests it for the selected scope.
Keep the reading version intact. First propose removing an optional branch
or redundant example as a unit, with the contribution, evidence and reader
questions that would disappear. Then consider merging duplicate explanations
and shortening individual sentences. A page target cannot authorize a change
of scope. If no safe cut fits, show the unresolved tradeoff to the author.

| Comparison | Question | Required context |
|---|---|---|
| Current base → candidate | What did this edit change or move? | Exact diff, affected intents, terms, evidence uses and remaps |
| Selected reading version → candidate | What has the reader lost across all rounds? | Original reader question, remaining visible explanation and the earliest inference that needs it |

For each affected question, locate a sufficient answer **at or before the
point of use** in the intended reading order. Check any replacement in
context. A valid move can shorten the passage. A definition moved after the
inference, an omitted figure, a hidden comment and a citation that requires
leaving the paper cannot by themselves introduce the concept in time.
If the selected passage excludes the earlier explanation, report the missing
context. Inspect the relevant visible scope before deciding it was deleted.

Report the result for each affected question in plain language.

| Finding | Response |
|---|---|
| An equivalent answer remains available in time | Cite it. A restatement or removal of a duplicate may stand. |
| The reader has lost a needed step | Show the earliest affected inference. Preserve the base or propose a scoped repair before calling the passage clear. |
| The change affects a proposition, denominator, assumption, evidence use or discourse relation | Apply semantic admission and obtain the author's decision. A parenthesis can carry scientific meaning. |
| The context, mapping or meaning is uncertain | Name what is missing. Hold the affected decision and allow unrelated work to continue. |
| The author retires the entire downstream argument | Check other uses first. Record the scope decision and release only the needs that no retained passage depends on. |

A remaining explanation can still be confusing. Distinguish the editor's
assessment of available text from an independent reader's actual response.
Record absence of a reader check explicitly. Preserve the existing audit
requirement for remaps. Do not convert “meaning preserved” into “reader
understood,” or require another author click for an equivalent restatement.

### 4. Recover without losing the comparison

If a human edits the source, keep the edit, reconcile against the current
base and revisit affected questions. Follow recorded split and merge lineage.
If an upstream fact changes, invalidate only the affected comparisons.
Never copy obsolete explanations back from the reading draft. Show the old
and new reader need, the author's reason and the replacement version when
the author selects a new baseline. Retain the old snapshot and prior reasons.
An unrelated round or deadline bypass cannot reset the reference. Record
unresolved work as debt under [ADR 0009](../adr/0009-revision-first.md).

### 5. Keep the existing division of work

Under [RFC 0004](0004-revision-handoff.md), Desk tracks the request to cut.
Writer holds the reading reference, meaning, impact and disposition. Suite
previews the authorized change. An independent reader receives only the clean
edition, never the expected answer or private notes. Reviewer reports the
observation. Keep a separate bounded fidelity comparison when required.
Core retains research provenance. This procedure sends no manuscript material
to Core and gives no permission to apply, publish or deliver a candidate.

## Alternatives

Freezing every word would obstruct a clearer paraphrase. Allowing any
rewrite that preserves a claim could discard a familiar figure or an
agreed paragraph sequence. Comparing only adjacent versions loses the
earlier reading goal.
Adding a form per concept repeats the maintenance burden that motivated V0.

## Risks and mitigations

Excessive reminders can bury the argument. Require a named reader difficulty
or dependency and test a version without the reminder. An inaccessible figure
or a changed audience can invalidate a previous judgment. Recheck what that
reader can actually see. Keep manuscript history and answer keys private.

## Acceptance evidence

The [V0 inventory](../v0-argument-map.md#inspect-an-existing-passage) locates
declared explanations, setups, later uses, and linked exhibits in a selected
passage. A missing literal phrase is a review prompt. A successful hit still
requires checking whether the reader can use the idea at that point. An
unchanged picture file does not prove that it appears in the same position
or that its caption still explains the labels.

Run the [paired cases and multi-round replay](../evaluation/explanation-review.md).
Then compare adjacent-only review with the proposed procedure on consented
edits, including a real shortening request. Measure missed explanations,
unnecessary objections, reader answers and author effort separately.
Document any added burden before considering automation.

## Unresolved questions

Which questions justify durable tracking? When does a cross-reference suffice
for the target audience? How often does the second comparison change a real
decision, and how much time does it cost?

## Future possibilities

If the manual trial warrants it, show the two comparisons together for the
selected paragraph in Paper Studio. Evaluate cross-file and figure anchors
before relying on them. W1 authorization and execution gates are unchanged.

## History

- 2026-12-23 — Opened for a V0 operator trial. No runtime behavior changed.
- 2026-12-24 — Added an optional read-only comparison of a selected frozen
  base, current base and target. Human review and the proposed trial remain open.
