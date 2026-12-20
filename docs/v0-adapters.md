# V0 local preview and independent reading

Writer runs two existing [Fu Research Suite](https://github.com/rka-project/fu-research-suite)
commands and the offline indexer from [review-academic-writing](https://github.com/rka-project/review-academic-writing).
Use trusted source checkouts. Point `--suite` and `--reviewer` at repository
roots, outside the paper workspace. The Suite defaults to a sibling checkout.
The tested baselines are Suite 1.4.0 and Reviewer 0.22.0. No adapter runs a
model, installs a plugin or writes back to a manuscript.

## Prepare an edit

Use the same [native plan v1](contracts/revision-handoff-v1/example/revision.json)
as Suite. Adapt it to the frozen packet and its Writer admission.

1. Select a single TeX or Markdown target. Use exact UTF-8 bytes for the base
   and every evidence file. Each approved evidence use has a `source_id`,
   `locator`, `scope` and optional packet-relative `path` (default `basis.md`).
   The plan must cite exactly the union of its edit's approved source IDs.
   Neither the manuscript nor the Writer record can serve as its own evidence.
2. For each admitted span supply its unique `old` text and proposed `new`
   text. Keep the target and protected context unchanged. A recorded split
   is a single native edit covering the original comment and sentence,
   linked to all the new intents. Preserve the order in `retained_as`.
3. Run Writer's `preview` with the plan and admission ID. Inspect the diff
   and then run `check --preview` with the resulting preview ID. The
   workflow independently rechecks the base, current rules, open requests,
   scope and intent mapping.

The adapter stages the native output in a private temporary directory in the
round and publishes it together under `preview/`. The files are `revision.json`,
`candidate/<target>`, `candidate-manifest.json`, `changes.diff` and
`raw-checks.json`. The native preview runs with `--candidate-dir` only.
The native fidelity check uses `diff --json` without declared-edit
downgrades. Major and critical findings remain inspectable and block
acceptance. The checker handles exact term locks and intent comments.
Numeric lint alone cannot determine whether an assertion is true.

Only one preview fits each round. Repeating it compares all files with
fresh output before reusing them. Any discrepancy calls for a fresh
round. The single-file profile rejects TeX input and import directives
before running lint because the native tool can follow includes.

## Prepare an independent reading

Use `reader` after the structural checks. Writer gives `review_packets.py index`
only a temporary plain-text edition and verifies the resulting snapshot ID.
The private source map stays outside the blind directory. Give a reader
only the approved visible edition or its bounded packet. Do not send the
round directory, review history or private intent comments. An index
identifies text. It does not represent a completed review.

## Offline regression checks

Run `python -m pytest -q tests/test_v0_adapters.py` from the Writer checkout.
For the optional native tests, set `RKA_SUITE_ROOT` and `RKA_REVIEWER_ROOT`
to trusted checkout paths if they are not siblings. Tests without these
checkouts still exercise the admission guards. Native tests use only
fictional data and disposable outputs. No network access is required.
