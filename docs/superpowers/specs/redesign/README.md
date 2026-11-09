# Redesign Docs — How to Follow

This folder contains **design and instruction documents only** for the Hypergraph/infinite-canvas redesign. No production code is implemented by these docs.

## Read order

1. `00-overview.md` — vision, constraints, principles, step map.
2. `step-00-preparation.md` — baseline, glossary, guardrails.
3. `step-01-core-contracts.md` — identity/attributes/structure/overlay contracts.
4. `step-02-command-control.md` — unified commands, policies, undo/redo seams.
5. `step-03-representation-system.md` — extensible representations and actions.
6. `step-04-canvas-overlay-model.md` — portals, virtual canvases, proxies, mutability.
7. `step-05-infinite-canvas-renderer.md` — DearPyGUI drawlist infinite canvas (no node_editor).
8. `step-06-persistence-migration.md` — formats, authority, migration from `.canvas`.
9. `step-07-feature-slices.md` — incremental delivery plan.
10. `step-08-extensibility-dogfooding.md` — extension points and self-hosting vision.
11. `checklists.md` — master checklists and final readiness gates.

## Rules

- Follow steps in order unless prerequisites allow parallel work.
- Complete every substep’s **Instructions** and **Verification**.
- Check items only when evidence exists (notes, tests, review, artifact).
- Do not start production code for a phase until its design is approved and an implementation plan exists.
- When implementation starts, use small commits, project test commands, and normal git discipline.

## Grounding

These docs were produced after a code-first analysis of `hypergraph-easy-library/src/hypergraph_easy/*` and `editor/*`, and a brainstorming discussion confirming: custom infinite canvas, extensible representations with representation-specific actions, portal/virtual-canvas overlays with local view state and linked read-only data by default, live references/proxies by default, named relations as wanted but not graph-UI-forced, and aggregation of attributes/structure/actions/representations.
