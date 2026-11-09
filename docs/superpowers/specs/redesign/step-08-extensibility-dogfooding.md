# Step 8 — Extensibility and Dogfooding

**Goal:** make the app easy to extend and eventually capable of organizing its own development.

## 8.1 Extension points

### Instructions
1. Define stable extension surfaces:
   - representation registration,
   - command registration/handlers,
   - attribute/structure serializers,
   - persistence adapters,
   - import/export adapters,
   - optional tool/process runners (sandboxed/policy-controlled).
2. Keep extension APIs narrow and documented.
3. Require namespacing for extension ids/settings/data.

### Verification
- A third-party/internal module can add a representation without forking core.

## 8.2 Code organization target

### Instructions
1. Organize code by aspect/capability, not by giant UI/controller files. Example target areas (final names to be decided in implementation planning):
   - `core/identity`, `core/attributes`, `core/structure`
   - `core/commands`, `core/policies`, `core/history`
   - `core/representations`
   - `core/canvas` or `core/projections`
   - `adapters/persistence`, `adapters/filesystem`
   - `shell/dpg_canvas`, `shell/menus`, `shell/widgets`
2. Keep one clear responsibility per module.
3. Add/keep comments per project rules (plain-English intent above functions/logical steps).

### Verification
- New contributors can find where to add an attribute, command, representation, or shell behavior.

## 8.3 Dogfooding vision (incremental)

### Instructions
1. Treat “organize the app inside the app” as a long-term validation goal.
2. Identify dogfood artifacts:
   - design docs/specs,
   - source files/modules,
   - tasks/bugs/decisions,
   - test plans/results,
   - run/output views.
3. Do not require full dogfooding before foundation slices are usable.
4. Use dogfooding to test representations (path/code/text/canvas/relations/properties) on real project data.

### Verification
- The roadmap includes at least one milestone where the redesign manages part of its own source/design artifacts.

## 8.4 Checklist — Step 8 complete

- [ ] Extension surfaces defined and namespaced.
- [ ] Target code organization documented.
- [ ] Dogfood artifacts/milestones identified.
- [ ] Dogfooding kept incremental, not blocking foundation.
