# Step 0 — Preparation and Guardrails

**Goal:** establish a safe baseline and shared vocabulary before redesign work.

## 0.1 Confirm scope and non-goals

### Instructions
1. Read `00-overview.md` and the current code-first analysis report context (domain/UI elements, no unified control, no undo/redo, mixed responsibilities).
2. Read old design docs for forgotten concepts, especially `docs/superpowers/specs/2026-10-30-hypergraph-workbench-design.md`, `docs/superpowers-analysis.md`, and relevant container/group specs. Record carry-over decisions.
3. Confirm with the project owner that this phase produces **design docs and instructions only** unless explicitly changed.
4. Record the chosen approach: **strangler redesign, new core + DPG shell, no node_editor**, default toolkit **DearPyGUI 2.3.1**.
5. Record **file/filesystem-first scope** for foundation representations/actions (show contents, read attributes/info, display images, show path/filename; safe file operations as later gated slices), while keeping the representation system extensible.
6. Record deferred areas (rich non-file editors, process runner, full relation UI, advanced file-op semantics, dogfooding workflows) as extension points.

### Verification
- The scope statement is written in the design set.
- Old-doc findings are reviewed and mapped.
- Deferred areas are visible, not forgotten.

## 0.2 Capture current-state inventory

### Instructions
1. List current runtime-relevant modules:
   - Core: `model.py`, `canvas.py`, `store.py`, `identity.py`, `listing.py`, `merge.py`.
   - Editor: `__main__.py`, `entry.py`, `window.py`, `actions.py`, `themes.py`, `colors.py`.
2. For each module, write a one-line responsibility and one-line redesign risk (coupling, missing seam, DPG dependency, mutation path, etc.).
3. Identify behaviors that must be preserved during migration (examples: load/save folder canvases, notes, boxes/groups basics, existing tests that still describe valuable behavior).
4. Identify behaviors that may be replaced (node-editor-specific interaction, current tab/container mechanics) if equivalent/better UX is delivered.

### Verification
- Inventory exists in this step or a linked appendix.
- “Preserve / replace / redesign” is explicit for major behaviors.

## 0.3 Baseline the repository

### Instructions
1. Ensure work happens in a git repository (this repo already is). Do not run destructive git commands.
2. Capture current status (`git status --short`) and note it in your working log.
3. Run the existing test baseline using project commands:
   - `./tasks.sh test-unit` (or `./tasks.sh test` if appropriate) and record results.
4. If tests require environment setup, use `./tasks.sh venv` first.
5. Do not “fix” unrelated failures as part of redesign documentation unless instructed.

### Verification
- Baseline command(s) and outcome are recorded.
- Any pre-existing failures are called out as baseline noise, not hidden.

## 0.4 Establish glossary

Use these terms consistently in all redesign docs:

| Term | Meaning |
|---|---|
| **Element/Object** | An addressable thing in the workspace (file-backed, note, canvas, relation, proxy, etc.). |
| **Attribute** | A focused data aspect (identity, presentation, data payload, mutability flags, etc.). |
| **Structure** | Relationships/containment/location graph (members, parent/location refs, relations). |
| **Action** | An operation/command/callback that can change state or trigger behavior. |
| **Representation** | A view + interaction contract for an object (image, path, editor, portal, graph view…). |
| **Canvas** | A spatial/document container of elements with layout/presentation context. |
| **Portal** | An in-place frame/view opening another canvas. |
| **Virtual-canvas** | A local overlay/projection of a canvas in the current canvas; local view state, linked data by default. |
| **Reference/Proxy** | A live link to the same underlying element/canvas, default cross-location mechanism. |
| **Real copy** | An independent copy created explicitly; fully editable as its own instance. |
| **Named relation** | Explicit stored relationship (depends on/implements/derived from/see also…), possibly cross-canvas. |
| **Command** | The only normal way to mutate state; supports validation, audit, persistence hooks, undo/redo. |

### Verification
- All later docs use these terms or define deviations.

## 0.5 Define module aggregation target

### Instructions
1. Adopt the target composition style:
   - **attribute modules** — small data components and schemas;
   - **structure modules** — references, containment, relations, projections;
   - **action modules** — commands/handlers/policies;
   - **representation modules** — rendering + interaction adapters;
   - **shell modules** — DPG/infinite-canvas UI integration.
2. For every new concept, decide which aspect(s) it belongs to before designing APIs.
3. Reject designs that put rendering, persistence, command policy, and domain data into one class by default.

### Verification
- Each redesign step names the aspects it introduces.

## 0.6 Checklist — Step 0 complete

- [ ] Scope/non-goals confirmed (docs-only unless changed).
- [ ] Approach and toolkit assumptions recorded.
- [ ] Current module inventory completed.
- [ ] Preserve/replace/redesign decisions drafted.
- [ ] Git/test baseline recorded.
- [ ] Glossary adopted.
- [ ] Aggregation target adopted.
