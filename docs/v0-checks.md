# Checking a selected manuscript passage

Use a private working copy of a short, contiguous passage. Keep the original
source untouched. The [worked packet](contracts/revision-handoff-v1/example/packet/record.json)
is a complete fictional example. Its approval, evidence and read-back
artifacts are examples only.

## Place each intent next to its sentence

Use a standalone comment immediately followed by one complete sentence on a
single physical line. A blank line may separate pairs. Give the comment an ID,
positive integer version and short description. Keep one live version per ID.

```tex
% writer-intent: timing@1 | Report the upper bound in the lab.
The timer reported latency below 12 ms in the lab.
```

The same mapping works in Markdown.

```markdown
<!-- writer-intent: timing@1 | Report the upper bound in the lab. -->
The timer reported latency below 12 ms in the lab.
```

V0 handles plain prose, standalone single-line comments, a simple TeX
document wrapper, TeX end-of-line comments and simple escapes such as
`\%`. It does not expand macros, parse multi-file papers, resolve Markdown
references or render PDFs. Use an extracted plain passage for citations,
math, directives, links, footnotes, code and complex formatting. An opening
gloss such as `(i.e. the unit)` or `(e.g. a district)` counts as part of
the sentence, with or without a comma after the abbreviation. Other
abbreviations and nested parentheses can still look like sentence boundaries.
Inspect the diagnostic and preserve the author's original words.

## Declare what the wording must preserve

The following fragment extends the worked record for a measured claim.
Keep the matching evidence use and actual author decision in the private
packet before asking for admission.

```json
{
  "paragraph_id": "results",
  "purpose": "State what the lab test established.",
  "owner": "author",
  "style": "State the measurement condition directly.",
  "intents": [
    {
      "intent_id": "timing",
      "version": 1,
      "text": "State a strict upper bound on observed latency in the lab.",
      "annotation": "Report the upper bound in the lab.",
      "claim_ids": ["c1"],
      "term_lock_ids": ["t1"],
      "example_ids": ["run"]
    }
  ],
  "claims": {
    "c1": {
      "actor": "The timer",
      "condition": "in the lab",
      "object": "latency",
      "quantities": [
        {"value": "12", "unit": "ms", "comparator": "below", "locator": "Table 1, row 2"}
      ]
    }
  },
  "terms": {
    "t1": {"label": "latency", "variants": ["response time"], "forbidden": ["speed"]}
  },
  "examples": {
    "run": {"parameters": {"site": {"value": "lab", "locator": "Setup, paragraph 1"}}}
  },
  "locked_spans": [{"intent_id": "timing", "text": "in the lab"}]
}
```

- Give each additional paragraph a key in `paragraphs` with a `purpose` and
  `owner`, and assign its ID to the corresponding intents. The top-level
  paragraph and owner are defaults. The optional `style` occupies one line.
- Use literal, case-sensitive phrases for actor, condition and object.
  An ordinary condition such as `after the first visit` can begin the
  sentence with `After`. Other characters, term locks and exact spans
  retain their case. A `context_claim_ids` link preserves a reasoning
  dependency without adding a literal requirement.
  A scoped term lock requires its label or an allowed variant and excludes
  each forbidden alias. A variant must still satisfy other constraints such
  as the claim's literal object. Use the optional `annotation` field for an
  exact check of the comment description. The record's `text` can be longer.
- Each visible digit-based quantity needs a value string, unit string,
  optional comparator and source locator. Declare each occurrence once,
  on a referenced claim, a numeric example parameter or the intent's own
  `quantities` list. Use the exact visible spelling, including separators.
  Supported comparisons include `below`, `at least`, `>`, `≤` and `≈`.
  A declared `at least` also accepts `or more` after the unit at a
  punctuation boundary. The corresponding upper bounds are `or fewer` and
  `or less`. A comparison against a base also flags a removed or changed
  trailing bound, including `exactly`, on a count without a declared bound.
  For `2.5 to 8.0 ms`, `2.5 ms to 8.0 ms` or `2.5–8.0 ms`, declare each
  pair consecutively in reading order with the same unit and a locator on
  each value. The checker recognizes lowercase `to` and the en dash.
  A change from `2 to 8 ms` to `2 ms and 8 ms` retains both values but
  loses the range. When comparing the same intent version against a base,
  `range_changed` flags changes in recognized pairs. A single draft with
  two separately labeled values cannot reveal that earlier relationship.
  Check the intended meaning of ranges across merges and splits manually.
  For counts the visible noun acts as the unit. Unmapped digits, including
  digits in identifiers, need review. Non-numeric example parameters bind
  a literal value and locator.
- Use `locked_text` on an intent to protect the exact sentence. For one
  unique literal inside a sentence use `locked_spans`. A plain string
  applies file-wide. An object can restrict the lock by `intent_id` and
  `target`. A lock cannot be satisfied by a hidden comment.
- An intent with `force` set to `planned` must retain a recognized prospective
  cue and avoid past-result cues. This conservative English check can flag
  legitimate wording and miss subtle changes. A passing check cannot
  establish scientific support, logical equivalence or clarity.
- For the same intent version, a change in the count of explicit English
  negations such as `not`, `cannot`, `never` or `without` requires review.
  This can flag equivalent wording such as “not possible” and “impossible”.
  An unchanged count can also conceal a change in what the negation covers.

An optional `review_prompts` list asks the author about two changes within
an intent version. A single actor and object may have traded places, or a
planned activity may now sound complete. The first can also occur in a
passive paraphrase. These prompts leave the reader text available. An
explicit `planned` constraint remains binding. Neither a matching count nor
a matching term establishes that a measurement supports a new interpretation.

## What a Term Lock can miss

The check applies to each sentence whose intent lists the lock in
`term_lock_ids`. A sentence containing “reach, also called spread” satisfies
a lock on `reach` if `spread` has never been declared forbidden. A different
sentence with no such link can use even a forbidden form without triggering
that lock. A changed sentence can appear in `impacted` with no term issue.

Use the [reproducible cases](evaluation/explanation-review.md#when-the-locked-word-survives)
to distinguish literal checks from the [manual concept review](design/language-and-revision-protocol.md#term-locks-across-revisions).
The CLI does not discover synonyms, validate definitions or inspect artwork.

## Compare a revision

Source locations are zero-based UTF-8 byte offsets. `comment_start` includes
indentation. The half-open interval `[start, end)` covers the sentence,
excluding surrounding whitespace, a trailing TeX comment and line ending.
Only use these offsets with the exact frozen source. Human edits appear in
`impacted`. A changed upstream claim, evidence use, term, example, paragraph,
approval or lock reopens its linked intents for inspection. A style-only
change does not alter those dependencies.

Every merge or split needs a [versioned remap](contracts/revision-handoff-v1/README.md).
Keep the old entries with `status` set to `retired` and include the new
versions in the record. Retire contiguous groups in order. When the writer
asserts preservation, compare the declared links, quantities and force
across the group. A split may redistribute links across its new sentences.
The assertion still requires an independent audit before acceptance.
Changing meaning needs a researcher's decision. Uncertain effects block
the affected work.

Each issue identifies its code, reason and, where available, intent and
one-based line. Fix the record or return to the relevant decision. The
checker never rewrites the manuscript. An issue withholds the reader
edition. Only the visible edition may be indexed for a blind read. Keep the
diagnostics, sentence map, comments and source details private.

## Compare a selected reading round

For a shortening request, the optional `check --reading-round ID` returns
an additional private `reading_comparison` object. Choose the frozen
**base** of a round from this paper. Neither an accepted preview nor the
latest commit automatically becomes the reading reference. To use a
subsequent document revision, freeze the observed version first.

| Field | How to interpret it |
|---|---|
| `reading`, `base` | Round, base revision, manifest, rules and exact source digest for each frozen packet. Both use the same manuscript path. |
| `target_source_sha256` | Digest of the actual passage bytes. For a preview the outer `candidate_sha256` still identifies the candidate **manifest**. |
| `base_to_target` | Changed sentence groups in this edit, in reading order. |
| `reading_to_target` | Changes from the selected reading version, including earlier edits still present. |
| `record_impact_since_reading` | Intent IDs affected by differences between the two base records. Compare the records themselves for the reason. |
| `other_files_since_reading`, `rules_changed_since_reading` | Extra packet files added, removed or changed between the two bases, and whether the instructions changed. File hashes cannot tell whether a figure remains visible or correctly placed. |
| `unavailable` | Issue codes grouped by the edition that failed. If present, both comparisons are `null` and the command exits 1. An empty change list means the checked sequence matches. |

Each group shows the visible sentences before and after, their versioned
intent and paragraph IDs, and their one-based source lines. The following
sentence in the target provides context. It may have no dependency on the
edit. Moving text can appear as a deletion and insertion. This comparison
never supplies a remap, an approval, a comprehension score or a reader verdict.

A missing or corrupt round, mismatched file or stale working packet stops
the comparison with exit 2. The ordinary check remains available separately.
The report is for the author and editor only. Send only the existing
`blind/reader.txt` to a first reader.
