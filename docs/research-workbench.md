# Research Workbench

Use this local pilot to decide what a paper should say while the research is
still changing. One paper can hold several possible arguments. Each argument
has its own outline and discussion. Only Main supplies the current planning
packet for technical review.

## Start locally

Use Python 3.11–3.13 on macOS or Linux. From the Writer checkout, set up
the environment once.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./scripts/start-workbench.command
```

On macOS you can double-click the [launcher](../scripts/start-workbench.command)
after setup. Open [the local Workbench](http://127.0.0.1:8766/) and keep the
terminal open. Ctrl-C stops it. Start it again with the same library to resume.
The launcher creates `writer-workspaces` beside the checkout. If that location
is shared or inside another Git repository, choose a private directory instead.

```sh
.venv/bin/python -B -m rka_writer.workbench \
  --library "$HOME/.local/share/rka-writer/papers" \
  --core http://127.0.0.1:9712 --port 8766
```

The browser and server run on this machine. Keep the loopback port private.
The library contains local plaintext records, including the source material
you select. Use a trusted single-user computer. Keep backups of the entire
library outside Git. The server refuses a library in a Git checkout or a
directory accessible by other users. The interface is in English. Research
notes and fields can use other languages.

## Try a pivot in the example

1. Choose **Try the example**. Two mobile library routes have different
   rankings by district coverage and visitor count. In **Argument**, find the
   claim about those rankings and inspect the pilot log.
2. In **Outline**, select **Explain the reversal**. Use **Trace** to find
   the reader question, the claim, the earlier definition and the two
   sentence intents. The diagram connects neighboring columns. The lists
   include other dependencies, such as an earlier explanation or a figure.
3. Choose **New narrative** in **Argument**. Give the alternative a name.
   Change the reader from a city planner to a library visitor. Preview the
   effect before saving. Inspect the original in **Narratives → Compare**.
4. Try another change to a different field on Main. **Review adoption**
   shows how the two plans combine. Choose a side for each conflicting edit,
   check the resulting order and record the reason for adoption. Cancel to
   keep both versions separate. Earlier decisions remain in **History**.
5. To set an alternative aside, switch to Main and choose **Archive** in
   **Narratives**. Leave a short reason so you can recall why it lost favor.
   **Archived narratives → Restore** brings it back with its discussion.

The example is fictional. Its observations, drawings and any decisions you
make in it stay in that paper.

## Build a plan from research records

Choose **New paper**. Select a Core project to work with its records. If
the project has active research questions, **Start from Core** lets you use
one as the basis of the paper. You can refine the wording for this audience.
Editing the question later lets you choose another saved decision or detach
the original. A local-only paper can start without Core. Choose a new linked
paper if you need a different project.

If a draft already exists, expand **Working from an earlier version?**
Record the document, the decisions available at that point and what remains
to check. Each has its own optional date. The **Starting point** panel
preserves this initial context for the paper. A blank date stays unknown.
Date badges compare calendar days on the local device. They cannot order
events on the same day or establish which material was submitted.

| View | Author's task | What persists |
|---|---|---|
| Core library | Search by keyword or exact ID. Follow a journal to its claims and a claim to observations. Inspect scope, limitations and contrary evidence. | Browsing stores no source record. Selecting one saves the returned bytes, record identity, locator, use and time. A selected claim also retains its originating journal. |
| Selected sources | Check a snapshot, add a local observation or define a term. | Local observations retain their supplied locator and have no Core verification. A term can have a definition and allowed variants. |
| Argument | State the question, audience, tentative thesis, publication claims and narrative. Mark only the claims that underpin the whole narrative as central. | Each claim assigns its own role to a source. A central claim influences all sections. A narrower claim affects the items that depend on it. |
| Outline | Give each section a job. Set a purpose, reader question and takeaway for each paragraph. Attach claims, earlier explanations, sentence functions and terms. | Park unfinished paragraphs outside the outline. Moving a paragraph keeps its intents with it. |
| Trace | Check the basis of a decision or the consequences of a change. | Links come from the plan. Missing links and unrecorded assumptions still require author judgment. |

**Paste outline** appends a group of items after one preview. Use one heading
per section, one bullet per paragraph and indented bullets for sentence
intents. Fields after each vertical bar are optional. A heading may include
its purpose. A paragraph can include a reader question and a takeaway.

```text
# Motivation | Establish why a decision is needed
- Compare routes | Why do the rankings differ? | The measures count different populations.
  - State which districts each route reaches.
  - Explain the effect of counting visitors instead.
# Methods
- Describe how the pilot records repeat visits.
```

All headings are peers. A paste can contain up to 300 items and 64,000
characters. A malformed line stops the entire import. A plan is limited to
256 KiB of structured JSON. Captured files are stored separately. Attach
claims and sources explicitly after importing.

## Review one claim

Suppose a pilot covers one week. A collaborator asks whether the district
ranking holds throughout the year. The log covers the pilot week. A later
instruction asks the team to keep that boundary. The log supports the
comparison. The instruction explains how the author wants to use it.

1. From **Trace**, select the publication claim and choose **Edit**. Under
   **Researcher decisions**, search **Researcher input** for a phrase from
   the earlier discussion. Switch to **Core decisions** to inspect decisions
   by other contributors too. Read the original and its attribution before
   choosing **Use this direction**. Enter *Report the pilot week only* under
   **What applies to this claim?** and revise **Scope** if needed.
2. Alternatively, start in **Core library**. Open a PI journal entry or a
   decision, select a publication claim and choose **Decision for this claim**.
   With a local paper, add a local observation and select it under
   **Researcher decisions**. Its status remains local. One source can guide
   several claims with different scopes. A decision link cannot also serve
   as evidence for the same claim.
3. Choose **Review change**. Compare the proposed fields and **Source wording**.
   **Evidence and context** records the role, location and limits of the
   evidence. **Review without rewriting** groups dependent sentences by
   paragraph. Earlier confirmations appear when the current Main snapshot
   covers the change. Check an unrelated passage and each protected exhibit.
4. Under **Save to**, choose **New alternative…**, give it a name and save.
   A change to an existing item on Main defaults to a new alternative when
   you supplied a historical starting point. You can change the destination.
   Saving an alternative keeps the main plan and its packet intact.
5. Reopen **History → Change report**. The report checks both saved plan
   versions and the recorded file digests. It shows the original attribution,
   your rationale and any source concerns known at save time. **Verification
   details** covers the declared plan. Check the current sources separately.
   A direct edit updates fields. A dependent item needs a reading check.
   An item outside scope has no recorded path from this change.

**Copy local link** returns to that specific report while the local server
is running at the same address. It provides no remote access to the library.

**Find mentions of this journal** searches bounded pages of the same
project for the exact journal ID in text. Follow **Search more entries**
when available. A text reference is a lead for review. Only an explicit
source status or successor field establishes that the origin was replaced.
Even an exact byte match may describe a superseded entry. Inspect a
successor before changing a binding. Selecting a source never imports
an approval.

## Discuss and confirm

Select an item and choose **Discuss**. In **Ask the plan**, try
`What supports this?`, `What depends on this?` or `还缺什么？`.
The local replies use declared links and recorded reasons. A request such
as `Change the purpose to explain why the rankings differ.` or
`把段落目的改成解释两个排名为什么不同。` creates a candidate change. Review it
before saving. Other questions can stay open in the thread.

Use **Research note** or **Collaborator feedback** to preserve the original
words and attribution. For broader discussion, choose **Copy context**,
inspect the selected fields and up to eight recent entries for that item,
then choose what to share in your own subscription session. A session can
return a short note or the JSON shape shown under `response_format`. Paste
the latter as an **External proposal** for the same item, branch and version.
Writer checks the fields, shows the change and waits for the author. It never
sends a message, authenticates to a model or runs a model.

For **Collaborator feedback**, use **Respond to feedback**. Record the
researcher and the reason. Choose **Keep as written** to preserve the item,
**Clarify locally** to identify where an explanation is needed, or
**Discuss technical meaning** to identify the underlying question or claim.
The latter two can point to another item. Use **Propose an edit** on the
response to review a change. **Revisit response** retains the earlier
attribution and reason. An outdated proposal cannot be applied to a new base.
These are local research notes. They neither resolve a Desk request nor
issue a technical confirmation.

Use **Technical review** on Main when a choice is ready. **Create snapshot**
records a base for comparison. Select only the items you intend to confirm,
read the evidence and unresolved issues, then enter the researcher's name and
reason. The name records attribution. It does not authenticate identity.
Confirming one claim leaves the rest of the plan open. A decision about
meaning grants no permission to generate prose or change a manuscript.

## Changes, recovery and limits

- Core access uses public project-scoped reads, including the read-only claim
  verification query. Keyword matching runs locally over bounded pages.
  **Search next pages** continues the scan. Current research questions come
  from up to 40 entries in the project map, checked against decision records.
- Opening a linked paper checks the project change cursor. With captured
  sources, a visible paper checks again on focus and every 30 seconds.
  These periodic checks pause during modal edits. **Check for
  changes** rereads the selected records directly. Technical confirmation
  rereads the relevant sources. Changed or unavailable sources hold the
  affected decision for review. Unrelated work can continue. If a journal
  changes, inspect and update it before selecting its dependent claim again.
- New selections are read again at preview and save. Other linked sources
  use the last available check until explicitly rechecked. A changed check
  in the affected scope, a new superseding response or a changed destination
  invalidates its preview. A historical report never refreshes from Core.
- A change to Main updates the private V0 packet. Branches keep their own
  versions. Changes require the previewed base and content. If another tab
  saved first, reload and compare. Use **History → Fork from here** to explore
  an earlier version. Keep manual edits out of the managed packet. If an
  external edit is detected, preserve both copies before reconciling them.
- This pilot has no live multi-user editing, host runtime, prose generation,
  shared-document delivery or automated review of scientific merit. For
  existing manuscript work use the [V0 revision workflow](v0-quickstart.md).

## Verification

The [contract tests](../tests/test_workbench.py) use fictional public
responses. The optional [browser walkthrough](../scripts/workbench_smoke.mjs)
starts its own temporary library with Core offline. It exercises the evidence
map, a Chinese discussion, a proposed change, imported structure, adoption,
technical confirmation, a server restart, a scoped alternative, feedback
responses and a saved report. It requires a developer
installation of Playwright with Chromium. Set `CHROME_PATH` to select an
existing browser. Neither Node nor Playwright is required to run Writer.

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q tests/test_workbench.py
PYTHON=.venv/bin/python node scripts/workbench_smoke.mjs
```

The interface uses the RKA project mark, [Geist](../rka_writer/workbench/assets/geist-LICENSE.txt)
and a local subset of [Lucide](../rka_writer/workbench/assets/lucide-LICENSE.txt).
