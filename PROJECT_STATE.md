# PROJECT_STATE.md — Hypergraph Workbench

High-level progress. Updated after every logical change.

## Phase

**Design** — no code yet. The design doc is not written, the build gate is not passed.

## Progress

- [x] Handoff material read (`docs/colibri-chat.json`, `current-results.txt`, `my-last-question.md`)
- [x] Git repository created, initial commit
- [x] Requirements clarified with the user (round 2)
- [x] Working process written into `AGENTS.md`
- [ ] Root-of-truth decided: **project document** (agreed 2026-10-30)
- [ ] Library workflow approach picked (editor-first extraction vs library-first)
- [ ] Design doc written and approved
- [ ] Implementation plan written
- [ ] Phase 1 — Model (dataclasses + tests, no UI)
- [ ] Phase 2 — Canvas (infinite canvas, nodes, notes, arrows, groups, save/load)
- [ ] Phase 3 — Store (folder-based, safe for several processes)
- [ ] Phase 4 — Graph (hypergraph layer; groups as hyperedges)
- [ ] Phase 5 — Perspectives (per-node renderers, pane forms)

## Decided

| Decision | Date | Source |
|----------|------|--------|
| The project document is the root; the hypergraph is a layer inside it | 2026-10-30 | user |
| The user chooses how each node is represented; pane form is secondary | 2026-10-30 | user |
| Editor is not built around the hypergraph | 2026-10-30 | user |
| Expand/collapse is view state, elements are not copied | 2026-10-30 | proposed, pending approval |
| Security is out of scope; node types may call the OS freely | 2026-10-30 | user |
| Work top-down, small steps, model + test before UI | 2026-10-30 | user |

## Open

- How the library is developed relative to the editor.
- Storage format and the "several programs, one object" problem.
- Meaning of "config-free resolutions" mentioned by the user.
