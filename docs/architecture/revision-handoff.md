# How a collaborative revision moves between projects

The PI approved the responsibilities in [RFC 0004](../rfcs/0004-revision-handoff.md).
The [v1 messages](../contracts/revision-handoff-v1/README.md) are proposals.
Solid lines show ownership or native capabilities. Dashed lines show proposed
handoffs or separately authorized actions. No arrow schedules an agent.

## System boundaries

```mermaid
flowchart TB
  subgraph input["Independent sources"]
    direction LR
    MS["MinuteShelf · meeting and evidence IDs"]
    Mail["Mail · thread and message IDs"]
    Doc["Git / Overleaf · observed version, bytes and comments"]
    Core["RKA Core · claims, scope versions, evidence and PI decisions"]
  end
  subgraph local["Private paper workspace · one logical ledger"]
    direction TB
    D["Proposal Desk · requests, owners, history and delivery"]
    W["RKA Writer · intent, dependencies, locks and author decisions"]
    Ledger[("Writer ledger · finding references, author actions, impact and remaps")]
    S["Fu Research Suite · native plan v1, exact preview and raw checks"]
    R["review-academic-writing · independent observations and fidelity audit"]
    D -.->|request| W
    W -.->|admission and frozen scope| S
    S -.->|preview and candidate manifest| W
    W -.->|clean snapshot or separate comparison| R
    R -.->|review for this preview| Ledger
    W --> Ledger
    W -.->|disposition| D
  end
  MS -.-> D
  Mail -.-> D
  Doc -.->|comments| D
  Doc -.->|base and intervening edits| W
  Core -.->|project-scoped public reads| W
  PI["Researcher · semantic decisions, acceptance and separate permissions"]
  PI --> W
  PI -.->|authorize a specific action| Out["Document update or reply"]
  D -.->|approved target only| Out
  Out -.-> Doc
  Out -.-> Mail
  Out -.->|delivery after read-back| D
```

The host can be Codex or Claude Code. The tools exchange local artifacts and
retain their own interfaces. Writer V0 never dispatches inference. RKA App
can manage a Core installation. Neither the App nor ARIS is a prerequisite.

## One round, including paths that stop early

```mermaid
sequenceDiagram
    actor P as Researcher
    participant D as Desk
    participant W as Writer
    participant C as Core
    participant S as Suite
    participant R as Reviewer
    participant G as Document or mail
    D->>G: Read scoped occurrences and observed base
    D->>W: request · stable ID and exact event
    opt Research binding
        W->>C: Check entity, current scope and evidence
        C-->>W: Scoped response and limitations
    end
    alt Already addressed or currently blocked
        W->>P: Show existing text or the unresolved choice
        P-->>W: Retain, defer or revise the meaning
        W-->>D: disposition · no_change, reject, defer or reopen
    else Current author-approved meaning
        W->>S: admission · exact intents and editable spans
        S-->>W: preview · plan, changed files, diff and raw checks
        opt Separately requested review
            W->>R: Clean edition or scoped comparison
            R-->>W: review · anchors, coverage, verdict and stop advice
        end
        W->>G: Recheck current version
        alt Human edit, changed evidence or unresolved meaning
            W->>P: Preserve bytes and show affected decisions
            W-->>D: Defer or reopen affected work in a fresh round
        else Displayed candidate is current
            P->>W: Decide on this exact preview
            W-->>D: disposition · author decision and finding actions
        end
    end
    opt Separately authorized delivery of one specific action
        P->>D: Distinct authorization for target and content
        D->>G: Apply accepted change or send approved reply
        G-->>D: Read back observed version or message ID
        D->>D: delivery · verified, failed or unknown
    end
```

## What identifies the same change

```mermaid
flowchart LR
  B["Base revision + manifest of frozen packet"] --> A["Writer record and approved intent versions"]
  A --> E["Native plan · target path + edit index + original span hash"]
  E --> M["Changed-file manifest + diff"]
  M --> X["Clean edition hash + normalized index ID"]
  X --> F["Review run + candidate ID + block + quote"]
  M --> U["Author disposition on exact preview"]
  F --> U
  Q["Request event IDs"] --> A
  Q --> U
  U --> T["Delivery ID + action + target + content digest"]
  H["New evidence or human edit"] -.->|impact review and fresh base| B
  T -.->|read-back per destination| Z["Receipt and observed revision"]
```

The reader sees only the designated edition. The coordinator keeps the
mapping to private source spans. A review verdict never grants admission.
The [worked example](../contracts/revision-handoff-v1/example/revision-events.json)
ends with an accepted candidate and a pending document update.
