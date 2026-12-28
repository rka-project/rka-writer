# Language and Revision Protocol

- Status: Proposed operational detail under ADRs 0008 and 0009
- Date: 2026-09-14
- Review-pattern refinement: 2026-10-18 (Humanizer source review; no runtime qualification)
- Revision proposal: 2026-12-23, [RFC 0005](../rfcs/0005-explanation-before-compression.md)
- Parent: [Writer framework](writer-framework-synthesis.md)
- Evidence basis: [observation ledger](../research/2026-09-14-writing-workflow-observations.md)

In V0, an editor can try the revision steps manually on one passage. The
authoring runtime and UI remain deferred. Keep reusable review guidance
separate from manuscript changes and from the frozen Writer 0.2 skill.
A future skill can route tasks to these contracts. Prompts alone cannot
enforce access control, grant approval or replace coordinator validation.

## 1. Term proposal before term lock

### Inputs

The target concept, its role in the approved research question/claim, selected
field literature with locators, related concepts, current provisional labels,
reader background and any author-supplied naming preference.

Literature examples establish how a term is used in a source, not universal
consensus. A preferred paper supplies neither synonym equivalence nor automatic
permission to reuse its distinctive wording.

### Proposal fields

| Field | Question answered |
|---|---|
| Concept identity and version | What exactly is being named, independent of its label? |
| Definition and scope | What does the concept include and exclude? |
| Candidate labels and precedents | Where is each used, and in what sense? |
| Nearest contrasts | Why is this not the adjacent concept? |
| Example and counterexample | Which concrete cases delimit the distinction? |
| Recommendation and uncertainty | Why prefer one label; what remains unresolved? |
| Allowed forms | Canonical spelling, abbreviation, grammatical forms and contexts |
| Disallowed equivalences | Which substitutions would change meaning in this context? |
| First-use plan | Where is the term defined and what does the reader need first? |
| Impact and decision | Which intents/locations depend on it; who approved what version? |

Not every field needs a separate UI control. Show the meaningful contrast and
ask the researcher to select, edit, reject or defer. Permit a new term when
existing terms do not fit, with a precise definition and explicit approval.
Do not require false literature precedent for a genuinely new construct.

### Outcomes

1. Same concept, accepted label: record the scoped Term Lock and exact version.
2. New distinction or changed scope: reopen the affected scientific/discourse
   commitment before locking; do not disguise it as a lexical edit.
3. Insufficient information: record the specific question and block only
   dependent generation, not unrelated work.

Different terms can validly name different concepts. The same string can have
different senses. Exact term lint is a structural check; concept identity and
appropriate context require review. Do not globally replace aliases by regex.

### Term Locks across revisions

A lock belongs to a concept in a stated scope. Keep its definition, chosen
label, allowed forms and their contexts together. An author might introduce
“district reach (reach)” once and use “reach” thereafter. The long form may
need introducing again in a standalone summary. Quoted text, software fields
and names from cited work can retain their original spelling.

1. **Before editing**, identify the current source, the applicable lock
   version and the distinction that matters to the reader. Start with the
   author's latest wording. Inspect relevant definitions and prior decisions.
2. **After each edit**, compare the candidate with the base. Read new and
   moved text even where no lock is linked. Look for a second name for a
   known concept, a familiar name used with a different definition, or a
   short form whose introduction disappeared. Check the unit, actor and
   role in the argument before deciding that two expressions are equivalent.
3. **Before handing off a revision**, follow affected concepts across prose,
   captions, table headers and cells, figure labels, legends and callouts.
   Inspect the rendered edition when placement matters. Include unchanged
   occurrences that could now disagree with an edited definition. Identify
   the material actually checked and any unavailable sources or renderings.
4. **On the next round**, carry forward the author's decision and its scope.
   Check for reintroduced aliases against the active lock even if they were
   already present in the latest base. A change to the lock itself calls for
   impact review of its uses. Keep older versions and newer human edits intact.

| What the editor finds | Response |
|---|---|
| A new label appears to name the same thing | Show both uses in context. Propose the approved label locally if equivalence is clear. Ask the author before adding a permitted variant. |
| An approved abbreviation or a useful gloss explains the term | Keep it where its conditions hold. A definition can be longer than the label. |
| Two names refer to different objects, stages or units | Preserve the distinction. Explain the relationship where readers first need it. |
| The label survives but the unit or scope changes | Reopen the affected claim, evidence or definition. A wording substitution cannot settle the change. |
| The referent is unclear or a relevant asset is missing | Name the uncertainty and hold the affected judgment. Continue unrelated work. |

Group findings about one concept for the author. In the existing review,
show the lock, the competing wording and locations, the proposed local
change or reason to keep both, and unchecked material. A review of a figure
does not grant permission to redraw it. A choice for one passage does not
silently add a paper-wide alias. Keep edits within their authorized targets.

In V0, use the existing term record and intent links for literal checks.
Keep contextual exceptions and the first-use decision in the current rules
or intent description. The editor performs the broader comparison manually.
See the [worked example](../evaluation/explanation-review.md#when-the-locked-word-survives).

## 2. Grounded expression audit, not AI detection

### Inputs and allowed outputs

Read the selected manuscript span, its paragraph/intent plan, selected evidence,
scope/qualifiers, term locks, reader contract, applicable style and nearby text.
Missing context is reported as unknown, not reconstructed as fact.

Output an anchored issue list or a justified pass. The audit cannot rewrite,
select new evidence, strengthen claims, change terms or approve itself.

Each issue records:

- issue ID, document revision and exact span/anchor;
- observed problem and category;
- source/contract basis, not merely the critic's preference;
- reader consequence and severity with uncertainty;
- proposed disposition and the responsible decision layer;
- minimal allowed repair scope and protected meaning;
- researcher question, if a consequential choice remains.

### Checks and counterexamples

| Check | A real defect | Do not flag merely because |
|---|---|---|
| Informativeness | Importance/gap language adds no setting, mechanism or consequence | A sentence provides needed orientation |
| Scope and qualification | A vague reassurance hides the actual tested boundary | A hedge preserves material uncertainty |
| Mechanism clarity | Noun chains conceal who acts on what, when and why | The field uses a precise nominal technical term |
| Term identity | Stylistic synonym substitution changes the concept | A canonical term is repeated |
| Reader path | A transition asserts an unsupported logical dependency | A transition or preview is present |
| Redundancy | Repeated framing adds no necessary information or retrieval cue | Introduction and conclusion revisit a contribution |
| Audience fit | Implementation jargon appears before the reader can connect it to the scientific task | Specialized detail is needed in Methods |
| Style fit | Wording conflicts with an applicable endorsed preference | A word, punctuation mark or rhythm seems "AI-like" |

The deletion test asks what understanding is lost, not merely whether a new
empirical fact disappears. Signposting, definitions and logical connections
can be valuable without reporting new results. Sentence-length and vocabulary-
diversity statistics are observations, not universal quality targets.

### Apply the deletion test across drafts

First complete a reading version for the intended audience. When the author
later asks to fit a limit, find where each affected reader question is
answered in the candidate. Compare with both the previous version and the
author's reading version. A change elsewhere can remove the last explanation
even when this paragraph is untouched. Review a whole optional example or
branch before trimming a necessary step from every paragraph.

Keep a precise parenthetical restatement (i.e., a definition or equivalent
formulation) or a useful illustration (e.g., a concrete input and its
outcome) when it does work the reader needs. A shorter sentence, a nearby
figure or a well-placed reminder can do the same work. Check whether the
reader encounters it in time. Distinguish a missing explanation from an
unapproved change in what the explanation asserts.

### Reuse a running example

Explain the setup in full where the reader first needs it. When the same
example returns, retain the smallest reminder that identifies the setup,
then name the changed assumption and show what follows. For example, a
study might first compare plans by the share of districts served and later
ask whether the ranking survives a change in district boundaries. The
second passage can reuse the definition. It still needs to explain which
boundaries changed and why that could affect the ranking.

Before removing either explanation, locate the surviving one in the
reader's edition. An abstract or stand-alone summary may need its own
definition. A different population, denominator, time window or source of
evidence warrants review even if the label stays the same. If a proposed
cut drops a research commitment, check dependent tasks, evaluation criteria
and claims with the author. Recheck older suggestions against the latest
text so a second editor does not repeat a cut already made elsewhere.

The [V0 reading comparison](../v0-checks.md#compare-a-selected-reading-round)
can show changed passages and nearby context. It cannot determine whether
a repeated example still serves a purpose.

### Source-informed review patterns

The [Humanizer assessment](../research/2026-10-18-humanizer-review.md) supplies
candidate checks, not an installed skill, authorship detector or mandatory
rewrite pass. Use the following operational interpretations in the existing
audit. A pattern match alone is not an issue; show its effect on this reader
and the relevant intent, evidence or endorsed preference.

| ID | Inspect | Raise an issue when | Preserve / counterexample | Responsible layer |
|---|---|---|---|---|
| E1 | Inflated importance and vague authority | The sentence implies significance or support absent from the selected evidence | A bounded contribution or attributed, supported interpretation | Science if unsupported; expression for dispensable dressing |
| E2 | Staged openings, contrasts and closing lessons | The move adds neither a useful distinction nor orientation and repeats an established point | Real contrasts, necessary signposting and a consequence the reader still needs | Discourse; expression only if the intent stays fixed |
| E3 | Mechanical parallelism and repeated openings | Repetition obscures distinct relationships or creates needless reading work | Three genuine findings, deliberate parallel comparisons and repeated canonical terms | Expression or advisory preference |
| E4 | Hidden actors and vague relationships | The reader cannot identify who acts on what, or what relation the evidence supports | Useful passive voice and association wording when causality is unestablished | Science if the relationship is unknown; expression otherwise |
| E5 | Stacked qualifiers | Redundant wording can be removed without changing uncertainty, scope or attribution | Necessary may/only/under-condition statements, negative results and limits | Scope review before expression |
| E6 | Chat residue and decorative formatting | A wrapper or label interferes with the document's actual purpose | Quotations, required headings, definitions, ranges, mathematical notation and meaningful typography | Expression, subject to protected spans and venue rules |
| E7 | Reader mismatch | The passage repeats already-established context or assumes knowledge the intended reader lacks | Explanations needed in this section, even if familiar to the author | Discourse / reader contract |

Record the pattern ID as provenance, not as the justification. A selected
finding still needs the exact span, contract/source basis, reader consequence,
uncertainty, protected meaning and smallest responsible repair scope above.
Distinguish a supported defect from an author preference and an unassessed
passage. Permit no change, defer, reject and local author edit. Do not rank
authors or passages by an "AI score" or require a minimum number of findings.

Do not import word bans, punctuation bans, sentence-length quotas or automatic
paragraph restructuring. Read-only context can include neighboring paragraphs;
editing remains limited to the selected admitted intent. Record every split
or merge and audit it independently. Reopen the relevant decision for changed
meaning or paragraph function. [ADR 0009 D2](../adr/0009-revision-first.md)
allows equivalent remaps without a separate researcher decision.
An author's sample can inform a scoped preference, but cannot override facts,
Term Locks, quantitative relations or required disclosures. See RFC 0003 for
separate consent to generalize a local choice.

## 3. Route findings to the smallest responsible layer

| Finding | Route | Do not do |
|---|---|---|
| Unsupported scope or missing evidence | Scientific commitment | Rescue it with stronger rhetoric or an invented citation |
| Missing warrant, wrong paragraph job or duplicate reader move | Discourse plan | Hide the missing reasoning behind "therefore" |
| Concept conflation | Concept/term proposal; science if needed | Replace a word globally |
| Same-meaning clarity defect | One-intent expression proposal after admission | Rewrite the surrounding section |
| Personal preference only | Local edit or optional scoped calibration | Make it a scientific blocker or universal style rule |
| Correct and readable passage | Pass / no change | Manufacture work to satisfy a review loop |

An upstream issue may affect multiple intents. Review its plan/impact as a
bundle, then regenerate only explicitly selected admitted intents one at a time.
Read-only whole-paper inspection remains a separate, explicitly scoped route.

### Choose the smallest sufficient repair

Before a preview, identify the reader's question, the exact current passage
or artifact, the permitted change and the choices to preserve. For example,
“Explain what the shaded region means. Keep the axes, panel order and legend
colors.” If the current version already answers the question, point to the
answer and offer `no_change`.

| Difficulty | First repair to consider | When to widen the discussion |
|---|---|---|
| A reader cannot identify who acted or what was measured | State the approved actor, action or measurement at first use. Give an example if needed. | An unstated assumption or an unsupported capability needs a research decision. |
| Two sentences leave a step implicit | Restore the link within the admitted intent. Keep the paragraph's purpose and sequence. | If the argument still depends on information introduced too late, show the affected intents and propose a change in order. |
| A figure uses an unexplained symbol | Clarify the caption or nearby prose. If label edits are in scope, preview the exact label. | If the graphic itself encodes the wrong relation, flag the conflict and propose a separate correction for author review. |
| A heading starts on a new page despite room for text | Check for a forced break and inspect the resulting pages in a separate layout preview. | If reflow separates an explanation from its figure, revisit placement before considering cuts. |

A useful fix may add a full explanation. Even a one-word edit can change a claim. If an adequate repair
would change an agreed structure or exceed the authorized target, show why
the local fix falls short and seek a decision on the expanded scope.

Compare the actual diff with the permitted targets. For an affected figure,
compare the relevant rendered views with the agreed version, including labels,
order, visual grouping and references in the surrounding text. Distinguish
incidental page reflow from source edits. An unchanged asset can still be
cropped or separated from its explanation. If the rendering is unavailable,
report that gap. Figure and layout work stays outside the V0 text preview.

## 4. Calibrate author preferences without hidden learning

1. Ask which quality in a selected sample is useful and where it should apply.
2. Record a source-grounded observation or direct author preference, including
   confounders such as section type, venue conventions and technical subject.
3. Hold proposition, evidence, scope, terms and rhetorical intent fixed.
4. Show a small candidate set differing in one declared expression dimension.
5. Accept a local choice, author edit or rejection of all candidates.
6. Separately propose generalization with its scope, exceptions and examples.

Term equivalence is not a style preference. Removing "may" or adding a causal
verb may change science. A local acceptance must not automatically mutate the
profile. Check transfer on another admitted intent, not just the calibration
sentence. Whole samples remain excluded from realization; any short example
needs separate source-use approval and copy-risk review under RFC 0003.

## 5. Bound changes by their semantic effect

The surface category "grammar" or "punctuation" does not establish safety.
Only an explicit narrow mechanical policy may authorize automatic application;
meaning-uncertain changes require review. No new auto-apply policy is adopted
by this document.

A patch proposal identifies its issue IDs, exact base revisions, allowed
targets, protected spans, expected repair and applicable approval. A sentence
candidate still obeys ordinary admission. Changed bases require a fresh preview.

### Change report

Record each axis independently; `unknown` requires review:

| Axis | Examples |
|---|---|
| Scientific record | Unchanged / new claim or scope version / evidence interpretation changed |
| Expressed proposition | Preserved / restored omitted approved qualifier / narrowed / broadened / unknown |
| Evidence and citations | Selected uses unchanged / locator changed / support re-reviewed |
| Quantitative meaning | Value, metric, unit, denominator, comparator, condition, uncertainty |
| Concept and terminology | Lock version, new or returning labels and their locations, meaning changes, scoped exceptions and unchecked uses |
| Discourse and mapping | Function/order preserved or revised; anchors remapped |
| Revision scope and continuity | Authorized targets, actual changes, retained author edits and visual relationships, any unintended differences or unchecked areas |
| Explanation for the intended reader | Which inference depends on it, where the answer survives in this edition, what is missing or unassessed, and any actual reader observation |
| Style and authorization | Local choice only / separately approved profile rule; exact approvals used |

Example from report slide 62: restoring a previously approved condition can
leave the canonical claim unchanged while correcting what the sentence says.
Report both facts. If the condition was never approved, it is a new semantic
proposal. "Claims changed: none" alone is insufficient.

Matching numeric tokens is not enough: a preserved number can acquire the
wrong metric, unit or denominator. Deterministic checks cover declared literals
and references; numerical interpretation remains an evidence-grounded check.

Preserve quantitative operators as well: a strict lower bound is not an exact
value, an upper bound is not an observed mean, and approximation is not equality.
Compare mechanism and complexity assertions separately. Removing version
narration must not introduce a data structure, an algorithm, an O(1) claim or
a guarantee not present in the selected evidence. Unknown is not permission to
fill in a plausible implementation. Route these changes to science/evidence
review; neither fluent wording nor an author's style preference supplies proof.

The H1/H2 [regressions](../evaluation/w0-language-and-convergence-cases.md)
rehearse these boundaries with supplied semantic annotations. They do not
extract or validate those annotations from free text. A future model-backed
review must be evaluated separately against these cases and legitimate controls.

## 6. Stop, reopen or escalate

Before a patch, name the defect and what would demonstrate its resolution.
Afterward, check that condition and protected meaning. Permit pass/no change.
Exclude unrelated changes from the candidate and preserve newer human edits.
For recurring feedback, check the last disposition and the visible edition
first. A reader who still cannot explain a step provides a reason to revisit it.
Repeated failure triggers a question about evidence, warrant, reader path or
concept, not a command to "polish again". Do not impose a universal revision
count, metadiscourse quota or preferred vocabulary distribution.

Convergence is the author's accepted, adequately supported local argument with
understood scope and no unresolved material blocker. New evidence may reopen
it. Preserve the reason and affected dependencies; do not penalize a justified
pivot as instability. Optional style dissatisfaction can remain non-blocking.

Validate the protocol with [paired positive/negative cases](../evaluation/w0-language-and-convergence-cases.md).
For a shortening request, include the [multi-round comparison and controls](../evaluation/explanation-review.md).
