# Repository guidance

Read `README.md`, `STATUS.md`, `ROADMAP.md`, the active RFC, and all accepted
ADRs before changing this repository.

- Start with V0 revision state and rules for existing manuscripts. Preserve
  researcher control of the Authoring Graph. The old Writer skill stays frozen.
- Use the [offline workflow](docs/v0-quickstart.md) and the paper's current
  protocol. Never treat a simulated decision as permission for a real paper.
- Follow [ADR 0009](docs/adr/0009-revision-first.md) for V0 and intent remaps.
  V0 uses a per-paper workspace, a record, a deterministic check and an agent
  protocol. It makes no model calls and needs no UI. Pause the W0 synthetic
  walkthrough and host probes. W1 still needs its own authorization and gates.
- Do not restore plugin distributions or Reviewer skills to the active root.
- For cross-project revision work, read [RFC 0004](docs/rfcs/0004-revision-handoff.md)
  and its [proposed file exchange](docs/contracts/revision-handoff-v1/README.md).
  Keep Writer decisions authoritative and reader inputs free of private notes.
- Treat `legacy/core-import-v1/` as compatibility infrastructure, not as the
  future architecture.
- Preserve `docs/rka-writer-authoring-ir-and-convergence-protocol.md` as an
  untracked researcher design source unless the PI explicitly changes that
  instruction. The tracked RFC is its reviewable distilled artifact.
- Never generate large prose blocks without approved upstream semantic state.
  Respect dependency staleness, researcher decisions, locked terms, and the
  sentence-admission rule defined by the ADRs.
