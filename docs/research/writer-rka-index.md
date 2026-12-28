# Writer Design: RKA Record Index

- Design reviewed: 2026-12-23, earlier records preserved
- Local project: `rka_development` / `prj_01KKQM9JFG67GT5FGWTAHD9YE4`
- Pinned RKA entry: `jrn_01M2GP92G7QG3BFJXW5F75TC1C`
- Purpose: navigation and provenance, not an implementation or efficacy claim

Writer remains a subtrack of the development project. This index does not
replace Core project status or create a separate research truth store.
Repository documents explain proposals; the records below preserve authority,
evidence and historical context.

## Current authority

| Record | RKA ID | How to use it |
|---|---|---|
| [Minimal necessary editing](../design/writer-framework-synthesis.md#revising-an-existing-paper) | `jrn_01MAJFFDSPWS4TKY1HDRW9XHPC` | PI directive on revision scope and stability. Preserve agreed figures and structure when clarifying content. |
| [Explanation before compression](../rfcs/0005-explanation-before-compression.md) | `dec_01MAJ8P6582SRTF0E7GW3AS15M` | PI priority for scientific writing. The two-version review procedure remains provisional. |
| [Revision responsibilities](../rfcs/0004-revision-handoff.md) | `dec_01MAAQ08TKJN65JH90GP6F18RB` | PI-approved boundaries. The proposed file exchange still needs validation. |
| [V0 direction](../adr/0009-revision-first.md) | `jrn_01MAAH2BSX9FCYJGV4SK4E3130`, `jrn_01MAAH2G3ZEQ80G52M7EKW4CN0`, `jrn_01MAAH2JEYX2WG92PFKY1H8J61`, `jrn_01MAAH2ME0BJJW249HZC2GSDBS` | Revision checks first, remap every merge and split, defer UI and calibration. ADR 0009 is Accepted. |
| Research-question parent | `dec_01M071KCT1DKQHXGMPP906A0TH` | Connect Writer work to auditable claims and progressive drafting |
| Ecosystem/Writer rebaseline | `dec_01M1MZZXK74SNS0ZNMHE47QJPB` | Foundational direction, read with subsequent refinements |
| CONVERGENCE-2 | `dec_01M1PY125H61RR3GXB0KWV571W` | Validate before freezing; incremental exact commitment; separate structural, semantic and human checks |
| UI-2 | `dec_01M1PY0THCZN1V9Y3VEF9W02M7` | Paper-centered views and different interaction granularities; supersedes UI-1 |
| STYLE-2 | `dec_01M1PY0X8EG51QGGQC9X9YAZ75` | Optional sources, same-intent calibration and explicit generalization; supersedes STYLE-1 |
| RUNTIME-1 | `dec_01M1PKYTMA70XG0EVZPD7QSM2S` | Subscription-included-only execution; no API or paid fallback |

The rebaseline's older freeze-first language does not override CONVERGENCE-2.
Host qualification remains an open gate; accepted constraints are not evidence
that a specific adapter satisfies them.

## PI intent and scope

| Record | RKA ID | Standing |
|---|---|---|
| Cross-project design scope | `jrn_01MAAPZ8DD54P8KC9HG8DBGB23` | Design shared formats and update the participating repositories. |
| Full original researcher design | `jrn_01M1MYZW6QQ6YS5YAZ3VS5J476` | Verbatim source preserved, not overwritten by this synthesis |
| Earlier refinement authorization | `jrn_01M1PXZQWR64QY0C1Z0MKJB5HS` | Historical authorization behind accepted refinements |
| September 14 design/document scope | `jrn_01M2GMBXSFMASNFEYK9F1H866B` | Historical scope for the design-only consolidation; publication separately authorized afterward |
| W0 Workbench implementation scope | `jrn_01M2K872KJMH3RH8GSS0A91TM5` | PI authorizes the bounded local mock refinement, not W1 or production integration |
| October 18 review-design scope | `jrn_01M580RKGCSMZW2K528QT4PHW7` | PI authorizes Humanizer pattern adaptation, two regression families and organized RKA records; no commit/push or runtime expansion |
| October 18 publication follow-up | `jrn_01M581EKHZYF1ZR8H1GW18Q44C` | Subsequent PI authorization to commit/push, open a PR and merge after checks pass; no W1 expansion |

The full local researcher source remains ignored and untracked at
`docs/rka-writer-authoring-ir-and-convergence-protocol.md`. This consolidation
does not authorize tracking it, implementing a runtime or ratifying every
new proposed protocol.

## This consolidation

| Artifact | RKA record | Evidence status |
|---|---|---|
| [Revision handoff v1](../contracts/revision-handoff-v1/README.md) and [system diagrams](../architecture/revision-handoff.md) | `jrn_01MAAQSDRMGE730KJY0Z8W4X42` | Proposed exchange, offline examples and limitations. See the separate PI ownership decision above. |
| [Source observations and correction](2026-09-14-writing-workflow-observations.md) | `jrn_01M2GP2CP718AGP79TYFBXDFWQ` | Source-checked observations; implications labeled separately |
| [Framework synthesis](../design/writer-framework-synthesis.md) | `jrn_01M2GP3VTJ9P116Y07GK7215SN` | Proposed refinements and six unvalidated hypotheses |
| [Language/revision protocol](../design/language-and-revision-protocol.md) and [paired cases](../evaluation/w0-language-and-convergence-cases.md) | `jrn_01M2GP585ZC3KXBEXPM8R2TJ5B` | Proposed logical contracts and unexecuted tests |
| Miletić/Falk 2026 source | `lit_01M2GMJJ6QRQ0S3D0BN6NWEXXD` | Local PDF available; key section checked; Zotero lookup returned no match |

The 75-slide report's prompts remain source material, not repository
instructions. Its full-text/key-figure review is not a new full reading of
every paper in the older corpus. Exact local paths, SHA256 hashes and locators
are preserved in the source-observation record.

The old local literature audit reversed the clarity/excitement preference
direction in the Miletić/Falk pilot. The source ledger and derived audit now
carry a dated correction. The original PDF is unchanged. This result does not
establish a universal preference for AI text or a trustworthiness gain.

## Implementation and historical context

September 15 implementation record: `jrn_01M2K8VRXD3P6K02XNC2JTJB5B`.
The local mock now exercises supplied question/claim scopes and evidence-use
selection, editable warrants, term proposals/locking, separately adopted scoped
term/prose/tone profiles, and fixed-case no-change/review/repair paths. The
[engineering record](../evaluation/w0-prototype-verification.md) separates 64
Node checks, 37 Python checks and agent-operated browser observations from
researcher outcomes. Old browser archives and original design source remain
preserved. At its original handoff this follow-up was uncommitted; publication
was separately authorized on October 18. No runtime/model/Core connection was
added. The production protocol and real researcher workflow remain unvalidated.

The English W0 mock's engineering record is
`jrn_01M1SDSQTQX9EQBS9PFW3VQ4DX`; the initial prototype record is
`jrn_01M1QNFQASA2FSK7Y2KKRZ2J6E`. Supplied-text mock checks are not a completed
researcher walkthrough, host qualification or production authoring runtime.
See [current status](../../STATUS.md) for the open gate.

The older landscape cluster `ecl_01M0D8EN1FCXC89RS3DR2PFBZ0` is explicitly
reviewed as **historical**, still `not_current` and `needs_reprocessing`.
Its synthesis and seven unassessed claims remain preserved. The old prose-first,
post-hoc provenance prescription and Core-main snapshot do not govern current
Writer. No blanket claim reassessment or wider project cleanup was performed.

## Separate operational maintenance

`jrn_01M2GP6J60NW77J69CBZBPQCBN` preserves the PI's explicit approval of
all-project missing-only embeddings and the agent's execution observations.
Job `job_01M2GMJ70ADTT1NPFHE8EMP15T` completed **3/3** missing items in
11 seconds without changing configuration or replacing existing vectors.

The initial post-job snapshot found current-model metadata and actual vectors
for all 8,726 supported source records, including 2,501 in `rka_development`.
These are dated counts: the design notes added afterward increase them.
Coverage is not a content-hash freshness or full numerical validation claim.
Local LM Studio embedding is Core infrastructure, not a Writer generation
fallback, and successful backfill is not evidence for a design hypothesis.

Final September 14 read-back after the five subsequent notes: **8,731/8,731**
globally and **2,506/2,506** in `rka_development`, missing pairs **0**. No second
backfill was needed. Repository validation passed 37 tests and `git diff --check`;
these establish document/repository integrity, not scientific or human benefit.
The local consolidation made no commit/push, runtime or prototype changes;
publishing these documents is a separately authorized repository action.

## Next action and upkeep

Use one consented real case and a manageable subset of the existing W0
walkthrough/paired cases. Record observed author comprehension and effort;
investigate host billing/isolation read-only separately. Use those findings
to select minimal W1 contracts and request implementation authorization.

When the design changes, update the relevant protocol and this index; append
the reason/source in RKA and mark replaced interpretations explicitly. Preserve
PI originals and historical evidence. Keep scientific observations, proposed
methods, approved decisions and operational results distinguishable.

## October 18: Humanizer review integration

This extends the language/revision protocol under active CONVERGENCE-2 and
STYLE-2; it does not supersede those decisions or adopt an external skill as
execution authority. The pinned RKA navigation entry above now links this work.

| Record | RKA ID | Standing |
|---|---|---|
| PI scope and exact wording | `jrn_01M580RKGCSMZW2K528QT4PHW7` | Explicit bounded authorization |
| Source observations | `jrn_01M58108ZRBHW7RSWY4XKB03G1` | Checked source examples; not observed model failures |
| Design interpretation | `jrn_01M5810A836GX6KDZ2ZPYG1EC0` | Integrated E1–E7 review prompts; benefit remains a hypothesis |
| Engineering verification | `jrn_01M5811R67JA952ZQEXD0WZQBV` | 28 new checks; 92 Node and 37 Python checks pass; no semantic detector or human study |

The [source assessment](2026-10-18-humanizer-review.md) pins Humanizer 3.1.0 and
its source hash. [H1/H2](../evaluation/w0-language-and-convergence-cases.md)
rehearse lower-bound loss and invented implementation/complexity using supplied
annotations, positive controls and unknown/stale handling. They do not run a
model, alter the browser UI or qualify production behavior. A regression also
demonstrates the limit when an annotation itself misrepresents the text.
New records were read back for content, attribution and decision links; original
creation receipts were checked. Unrelated project maintenance was left alone.

## October 19: Review practice UI and Workbench design review

PI scope `jrn_01M58AM4YFGGKJNZFEE4R0HQSA` authorizes the English, Console-aligned
H1/H2 review/revise/confirm interface and a fresh design review. Implementation
and observations: `jrn_01M5A20Y9SDC4W996HYNBS3BMR`; detailed
[review](../evaluation/2026-10-19-workbench-review.md).

The underlying PR 7 is merged at `fba50e9482a8d2ca6078b75cd2dfbea64163a703`;
publication result `jrn_01M581JRZ18KKC7D8KVBJK4EQY` records that separate phase.
The UI follow-up was initially local on `codex/w0-review-workbench`. Subsequent
PI authorization `jrn_01M5B02KQ060TKD98XWJQPBWC3` permits commit/push, a PR and
merge after checks pass; it does not change the W0 or runtime gates.
It connects exact supplied strings to the prior annotation probe and stores
practice decisions separately from paper state. Custom prose stays unassessed.

124 Node and 37 Python checks pass; bounded browser checks cover H1/H2,
staleness, reload, paper isolation, keyboard confirmation and light/dark layouts
at effective390/768/1280px. These are agent-operated engineering observations,
not a researcher study, arbitrary-text analysis, production runtime or W0 exit.
Initial preview/browser-test failures and remaining design limitations are
retained in the review. Author comprehension and one real paragraph are the
next learning priorities; accepted architectural boundaries are unchanged.

## December 23: Explanations and stability across revisions

The current pilot follows ADR 0009. Earlier W0 priorities above describe
their original phase. The [V0 trial](../evaluation/explanation-review.md)
uses a fictional example. Keep actual manuscripts and individual reader
feedback private.

The [repair examples](../evaluation/explanation-review.md#test-the-scope-of-a-repair)
illustrate the later directive on minimal editing. A local explanation,
a change to agreed artwork and a layout correction have different scopes.
The examples are manual review proposals. The directive establishes no
fixed ladder of edits or automated approval rule.

| Record | RKA ID | Scope |
|---|---|---|
| PI direction | `jrn_01MAJ8MBHMSVM71AD9K6H315EH` | Explain the content before optimizing page count. |
| Observation | `jrn_01MAJ8N9FTC0F6BCBBS2N45QZM` | Private revision comparison and limitations of a literal term check. |
| Proposed procedure | `jrn_01MAJ8TVBKBR4R53T2MXH5SHNH` | [RFC 0005](../rfcs/0005-explanation-before-compression.md), controls and evaluation plan. Reader benefit has yet to be measured. |
