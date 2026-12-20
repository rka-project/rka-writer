# ADR 0009: Check manuscript revisions before building the authoring runtime

- Status: Proposed
- Date: 2026-12-18
- Decision owner: Chenglong Fu
- PI authorization: rulings of 2026-12-18, RKA directives `jrn_01MAAH2BSX9FCYJGV4SK4E3130`, `jrn_01MAAH2G3ZEQ80G52M7EKW4CN0`, `jrn_01MAAH2JEYX2WG92PFKY1H8J61`, `jrn_01MAAH2ME0BJJW249HZC2GSDBS`
- Refines: [ADR 0003](0003-researcher-decision-and-sentence-admission.md) (remapping) and [ADR 0008](0008-paper-centered-incremental-commitment.md) (learning before freeze and the W0-to-W1 sequence)
- Unchanged: ADRs 0001, 0002, 0004 and 0005

## Context

1. At least seven planning layers fell out of use within days. They were too
   detailed to maintain. Edits went straight into prose and rules accumulated.
   Nothing checked the manuscript against the plan or brought human edits back.
2. Handoffs, pinned notes and prompts kept obsolete rules in force.
3. Broad rewrites and applying every review finding caused the most damage.
   Scoped edits, exact matches and diff checks worked.
4. About a third of PI instructions were bare approvals. Some plans appeared
   to be approved faster than they could be read. The record shows no writer
   challenging a PI judgment or flagging conflicting instructions.
5. Writer already called for routing issues to the responsible layer, allowing
   no change, reviewing impact first and preserving human edits. Agents had no
   way to run those checks.

The evidence stays private. A sanitized observation ledger will follow in a separate PR.

## Decision

**D1. Deliver V0 before W1.** Defer the Paper Studio UI and pause the W0
synthetic walkthrough and host probes. V0 needs no UI and makes no model
calls, so it needs no host qualification under ADR 0005.

| V0 deliverable | Question it answers |
|---|---|
| Per-paper workspace with current rules, the record, an agent protocol and a review ledger | Where does the next agent pick up? |
| Record of claims (actor, condition, object, quantity and unit), terms and allowed variants, running-example parameters, a source locator for each number, paragraph purposes, text ownership and locks, and Sentence Intents | What must survive a wording edit? |
| Deterministic `check` command | Where does this manuscript version or diff depart from the record? |
| Agent protocol for pivots, collaborator input, new literature and outside skills | How should the agent handle each, and when must it stop and ask? |

**D2. Keep Sentence Intents.** ADR 0003 still requires semantic admission
before agent prose. One Sentence Intent corresponds to one sentence. In V0
each intent travels with its sentence as an adjacent manuscript source comment
readable by any agent client. `check` reports deleted intent comments.

Every merge or split is a recorded remap. At edit time the writer retires the
old intents, writes the new ones and links them with `merged-from` or
`split-from`. A remap that keeps every proposition, scope, quantity, evidence
use and discourse relation of the old intents is applied without a separate
researcher decision. The deterministic check verifies one intent per sentence,
one sentence per intent and no unlinked retirement. The change report lists
old and new intents side by side for review in bulk.

A remap that adds, drops, narrows, broadens or re-relates a proposition is a
semantic proposal and needs the researcher's explicit decision before
acceptance under ADR 0003. Whether a remap preserves meaning is the writer's
assertion, to be audited by an independent reader. A model's claim of
equivalence is not proof.

**D3. Keep one line of style guidance in V0.** The PI confirmed on 2026-12-18
that [RFC 0003](../rfcs/0003-researcher-owned-style-profile.md) calibration is deferred.

**D4. Keep the record current.** Limit it to what wording edits must preserve,
plus Sentence Intents. Check every change independently of the writer. Rewrite
the current record within a size limit instead of appending. List affected
passages after upstream changes and reconcile human edits back into the record.
Log debt when time pressure forces a bypass.

**D5. Protect private work.** Publish only aggregate observations from private
writing projects in this public repository.

**D6. Writer owns revision state and rules.**
[review-academic-writing#11](https://github.com/rka-project/review-academic-writing/issues/11)
proposes model-based meaning audits between versions and a cross-round review
ledger. [rka-core#284](https://github.com/rka-project/rka-core/issues/284)
proposes first-class records for current standing rules and PI directives.

## Consequences and limits

Authors may abandon the record again if they cannot rebuild it in about an
hour after a pivot. At roughly one entry per sentence, remaps and checks must
be cheap. Validate V0 by back-testing private revision history, then using it
once on real work. This decision makes no claim that V0 improves prose.

## Alternatives

- **W0 directly to W1.** Three months yielded no runtime. Recorded revisions
  offer better walkthrough evidence than a synthetic fixture.
- **Paragraph contracts alone.** The PI rejected the agent's proposal to drop
  Sentence Intents on 2026-12-18.
- **Explicit decisions on every merge or split.** D2 narrows this requirement
  in [RFC 0001](../rfcs/0001-authoring-ir-and-convergence-protocol.md#human-editing-and-recovery)
  to remaps that change meaning.
