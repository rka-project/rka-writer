# Convergence Protocol

The researcher works through epistemic, discourse and linguistic loops:
what can be claimed; what readers need in what order; and how the admitted
meaning should be expressed. Later insight can reopen an earlier commitment.

The [framework synthesis](../design/writer-framework-synthesis.md) consolidates
these loops. The operational refinements below remain proposals under
[ADR 0008](../adr/0008-paper-centered-incremental-commitment.md) and
[ADR 0009](../adr/0009-revision-first.md).

## A useful discussion, not a form sequence

Ask one consequential question with evidence and alternatives. Let the author
reason in natural language. At a commitment point, preview the exact coupled
changes and exclusions. One clear approval can cover that displayed bundle;
each generated sentence is still separately reviewed and accepted.

Keep storage, discussion, approval and generation granularities independent.
A decision scheduler recommends high-impact unresolved issues but allows the
author to choose focus. Do not require a fixed number of turns or options.

## Local readiness, global awareness

The [offline implementation](../v0-argument-map.md) distinguishes three
actions. Freezing a packet records its bytes. A technical decision binds
only the selected claims, contracts or intents to the displayed basis.
Selecting wording binds one supplied sentence to a current intent and the
versions of any earlier sentences that it depends on. A new use of an
unchanged figure does not reopen its design.

The author can change the working outline and compare it to the last
snapshot without creating a round. Keep unfinished branches visible.
When comparing two snapshots, traverse both graphs so that deleting a link
does not hide who relied on it. A restored string alone cannot reactivate
approval after a material change. An author can reaffirm the original wording
after reviewing its new basis.

In the Workbench a sentence's position follows its neighbor's stable ID.
An explicit reasoning prerequisite follows a specific version. Updating a
neighbor alone leaves an independent sentence's technical decision intact.
Reordering or changing an explicit prerequisite calls for another look.
History retains the original ordering rule for earlier decisions.

Each change report distinguishes the items actually edited, the unchanged
items that depend on them and the rest of the declared graph. The author
can inspect the path that puts a sentence in scope. Preserving a file and
preserving its use are separate checks. A retained drawing can disappear
from the paper when an author edits only a TeX reference.

Paper question, claim portfolio, Paper Spine, section purpose and paragraph
allocation ground the current target. Unrelated later sections may stay
provisional. Realization sees a compact paper capsule plus detailed paragraph
intent sequence and approved evidence/terms/style.

Human scratch text is permitted. Agent manuscript prose is not generated before
admission. Meaning-changing human edits reopen the relevant contract through
reconciliation without deleting or overwriting the edits.

## Change protocol

1. Preserve historical versions and current document bytes.
2. Identify downstream candidates using exact edges and consumed contracts.
3. Distinguish known-invalid, needs-review, preference review and unaffected.
4. Block affected production for invalid or unknown semantic effects.
5. Show impact and support explicit revalidation, revision, branching or
   retirement. Never silently rewrite or rebind.

## Preserve decisions across rounds

Use the current source as the edit base. Look up the last disposition and
the agreed structure where relevant. A reading version helps recover an
explanation. It never licenses restoring an old file over a newer human edit.

Distinguish what the editor can inspect, what the author permitted it to
change and what needs checking afterward. A caption edit may require reading
the whole section and inspecting two rendered pages. Its edit scope still
ends at the caption. If the drawing itself contradicts the approved claim,
surface that conflict separately. See the
[repair protocol](../design/language-and-revision-protocol.md#choose-the-smallest-sufficient-repair).

## What convergence means

Before a repair, identify the defect and what would count as resolving it.
Missing support returns to the scientific discussion; a missing warrant or
reader move returns to the discourse plan; concept conflation returns to term
selection. Only a same-meaning expression defect proceeds as local wording work.
Repeated unsuccessful polishing calls for that diagnosis, not another generic
rewrite or a universal maximum number of rounds.

Review the result against the stated defect and protected meaning. A correct,
readable passage can pass unchanged. Keep necessary qualifications, technical
repetition and useful signposting even when they look formulaic. Report a
restored omitted qualifier as a change to expressed meaning even when the
underlying approved claim remains unchanged.

A usable stable argument is the goal, not fewer edits or more locked objects.
Measure author comprehension, settled high-level meaning, accidental versus
justified reopening, hidden inconsistency, review effort and reader
understanding. A justified pivot is healthy research, not an error metric.

Style convergence is separate. A preferred tone update need not invalidate
science; a changed concept or scope does require review. An author's accepted
sentence edit does not silently alter their global profile.

A local target may settle when its required meaning/terms are approved,
material support and scope blockers are resolved, the reader can recover the
intended takeaway and the author accepts the expression. This is provisional
closure, not a ban on reopening when evidence or understanding changes.

See [RFC 0001](../rfcs/0001-authoring-ir-and-convergence-protocol.md) and the
[language and revision protocol](../design/language-and-revision-protocol.md).
Test a manageable subset of the [paired language cases](../evaluation/w0-language-and-convergence-cases.md)
within the [W0 walkthrough](../evaluation/w0-walkthrough.md), rather than turning
every writing session into a checklist of all cases.
