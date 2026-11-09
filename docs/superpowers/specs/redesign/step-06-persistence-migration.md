# Step 6 — Persistence and Migration

**Goal:** save/load the new model safely and migrate from current sidecar data where valuable.

## 6.1 Persistence boundaries

### Instructions
1. Decide what is persisted where:
   - shared/source data (files, canonical canvas/object records),
   - local overlay/view state (positions, representations, portal layout),
   - user/workspace preferences.
2. For file-backed objects, define authority rules: filesystem is authoritative for file existence/content where appropriate; workspace metadata augments it.
3. Keep persistence behind interfaces/adapters (not scattered `json.dump` calls in UI handlers).
4. **Carry-over behavior:** loading a folder/canvas with no existing workspace metadata should produce a usable default view in memory; do not write until the first real change (confirm exact policy). Autosave should use a short debounce/policy; no manual save required for normal canvas edits unless explicitly designed.

### Verification
- Local-only view changes and shared-data changes are not conflated.
- No-write-until-first-change/autosave behavior is explicitly decided.

## 6.2 Format and versioning

### Instructions
1. Use the **common/simple format** for this project: **versioned JSON documents/sidecars** (human-readable, diffable), aligned in spirit with the current `.canvas/` approach unless a specific migration decision changes layout.
2. Define document/record version fields and migration hooks.
3. Use namespaced extension data for representation-specific settings and future fields.
4. **Carry-over:** preserve unknown keys/namespaced fields on load/save where safe (forward compatibility). Do not persist stale live samples/runtime output; persist recipes/config/metadata when needed.
5. Prefer atomic writes for critical documents (current `store.save` uses temp+replace; preserve that safety property).
6. Define corruption handling: fail safely, backup/diagnostics where practical, never silently destroy user data.

### Verification
- A failed save does not leave a half-written canonical document.
- Format choice is documented; SQLite/op-log/CRDT are deferred unless evidence requires them.
- Unknown fields and non-persistence of stale live samples are covered.

## 6.3 Migration from `.canvas/canvas.json`

### Instructions
1. Inventory current fields from `model.py`/`store.py` (`id`, `kind`, `uri`, `presentation`, `hidden/missing`, `members`, `relation_*`, `behaviour`, `data`, `box`, `extra`, settings).
2. Write a field mapping table:
   - direct carry-over,
   - transformed,
   - represented as proxy/overlay/relation/representation setting,
   - deprecated (with reason).
3. Provide a non-destructive migration path:
   - read old format,
   - convert in memory,
   - write new format/versioned output or side-by-side as decided;
   - keep backups or reversible strategy.
4. Preserve unknown fields/namespaces when feasible.

### Verification
- Existing canvases with notes/boxes/positions/relations can be migrated or loaded through an adapter with documented fidelity.

## 6.4 Command log / undo persistence (decision point)

### Instructions
1. Decide whether undo history is:
   - session-only (simpler foundation), or
   - persisted/checkpointed (more complex).
2. If session-only, still persist final state reliably and document the limitation.
3. If integrating op/stamp ideas from `merge.py`, define compatibility and authority boundaries.

### Verification
- Undo/redo behavior and persistence guarantees are documented together.

## 6.6 Filesystem adapter rules (carry-over)

### Instructions
1. Carry over safe listing/display rules unless intentionally changed:
   - include normal folder entries except workspace metadata folders (e.g. `.canvas/`) as appropriate;
   - show dotfiles hidden by default/toggle;
   - do not follow symlinks by default;
   - skip sockets/devices/non-regular special files.
2. Keep filesystem reads tolerant (permission denied/missing entry => safe empty/marker behavior, not crash).
3. Separate “refresh/reload/watch” behavior into later slices; foundation can start with explicit reload.

### Verification
- Listing rules are explicit and tested during implementation.

## 6.7 Checklist — Step 6 complete

- [ ] Persistence boundaries defined (shared vs local view).
- [ ] File authority rules defined.
- [ ] No-write-until-first-change/autosave policy decided.
- [ ] Format versioning/atomic writes/unknown-field preservation defined.
- [ ] No stale live sample persistence rule defined.
- [ ] Old `.canvas/canvas.json` mapping table drafted.
- [ ] Non-destructive migration strategy defined.
- [ ] Filesystem listing carry-over rules defined.
- [ ] Undo persistence decision documented.
