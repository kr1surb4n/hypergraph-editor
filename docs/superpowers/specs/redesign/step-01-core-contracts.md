# Step 1 — Core Contracts (Attributes + Structure)

**Goal:** define the stable data/model contracts that everything else composes.

## 1.1 Identity contract

### Instructions
1. Define an **ElementId** contract:
   - globally unique within the workspace/system as needed;
   - stable across moves/renames where identity should survive;
   - distinguishable from filesystem paths and display names.
2. Define **Source identity** separately from **view/proxy identity** when needed:
   - a live reference/proxy may have its own placement/view id in a canvas while targeting a source element/canvas.
3. Define address/path contracts:
   - logical location (workspace/canvas/object path),
   - filesystem URI/path (when file-backed),
   - external/source URI (future-friendly).
4. Specify equality/hash rules: identity-based for entities; value-based for pure attribute components where appropriate.
5. **Carry-over (old design/current code):** preserve stable identity/repair goals where useful — derived IDs for untouched entries, **relative URIs** where the old model relied on them, and rename relink via filesystem hints/fingerprints (current code uses `st_dev:st_ino`). Never silently delete an unresolved reference/element; mark missing/unresolved and keep it recoverable.
6. Map migration from current `Element.id` / `derived_id` / `uri` / `identity.repair` behavior.

### Verification
- The design can represent: file-backed element, note, canvas, proxy/reference, real copy.
- Renaming/moving a source does not require duplicating identity rules in UI code.
- Unresolved/missing references are preserved safely.

## 1.2 Attribute components (composition)

### Instructions
Design small attribute components. Each component has: fields, defaults, validation, serialization shape, and whether it is shared/local/derived.

Recommended initial components (adjust names during implementation design, keep responsibilities):
1. **IdentityAttrs** — id, kind/type tags, source/address refs.
2. **PresentationAttrs** — x, y, w, h, z, rotation/scale if needed later, local style tokens.
3. **ViewAttrs** — active representation id, representation-local settings.
4. **DataAttrs** — payload/value (text, structured data, file metadata cache, command config etc.), with read/write policy hooks.
5. **VisibilityAttrs** — hidden/collapsed/missing/placeholder states.
6. **MutabilityAttrs** — read-only/read-write, can-change-location, can-change-data, copy-on-write/projection flags.
7. **ProvenanceAttrs** — source/original ref, projection/portal origin, copy origin, timestamps/actors if useful.
8. **ExtensionAttrs** — namespaced unknown/future data preserved across versions.

### Verification
- No single component owns rendering + persistence + command policy.
- Local vs shared aspects are explicit for the virtual-canvas overlay model.

## 1.3 Structure contracts

### Instructions
1. Define **containment/location structure**:
   - canvas contains placements/elements;
   - portals/virtual-canvases reference source canvases;
   - parent/child/navigation paths for file-manager-like enter/back behavior.
2. Define **reference/proxy structure**:
   - proxy target (element or canvas),
   - resolution rules,
   - broken-reference behavior (missing target, read-only fallback).
3. Define **named relation structure** (contract now, full UI later):
   - relation id/type/kind,
   - endpoints (n-ary future-friendly; start with binary if simpler but do not block n-ary),
   - directionality/labels metadata,
   - cross-canvas endpoint addressing.
4. Define **membership/grouping structure** if retained:
   - groups as explicit structure/objects, not ad hoc flags scattered in UI code.
5. Keep filesystem hierarchy and workspace graph related but not conflated.

### Verification
- The structure can express: element used in multiple canvases, portal to canvas, named relation across canvases, file-backed folder/file location.
- Graph relations do not require DPG link widgets.

## 1.4 Overlay/projection data rules

### Instructions
1. Specify the overlay record for a virtual-canvas/proxied element:
   - **local:** position, representation, presentation, local UI state;
   - **linked:** data/values by default, source identity/location;
   - **guards:** data read-only by default; source location read-only; location/data changes require explicit enablement or special commands; real copy creates independent instance.
2. Define precedence/resolution order when reading an object in an overlay:
   - local view attrs override view;
   - linked data reads from source unless copy/override exists;
   - writes rejected or redirected by policy/command.
3. Define “make real copy” semantics:
   - copies required attributes/structure/data;
   - assigns new identity (or copy identity rules);
   - records provenance;
   - detaches data/linkage as specified.
4. Define how nested overlays behave (portal inside portal) at contract level.

### Verification
- The model supports “browse safely by default, escalate explicitly”.
- Local layout does not accidentally mutate shared source layout/data.

## 1.5 Serialization/versioning contract

### Instructions
1. Design versioned serialization envelopes for:
   - core object records,
   - canvas/workspace documents,
   - overlay/proxy records,
   - relation records,
   - representation-local settings (namespaced).
2. Preserve unknown namespaced fields where safe (forward compatibility).
3. Define canonical IDs and references in serialized form.
4. Plan migration adapters from current `.canvas/canvas.json` element shapes.
5. **Carry-over:** preserve the principle of not persisting stale live samples/noisy runtime state; persist recipes/config/metadata when needed, not transient output.

### Verification
- Old data can be read or migrated without silent loss of critical meaning.
- New components can add namespaced fields without breaking older readers when feasible.

## 1.6 Checklist — Step 1 complete

- [ ] Identity/source/proxy/address contracts defined.
- [ ] Attribute components defined with local/shared/validation rules.
- [ ] Structure contracts defined (containment, proxy, relations, grouping).
- [ ] Overlay precedence and mutability rules defined.
- [ ] Real-copy semantics defined.
- [ ] Serialization/versioning/migration contracts defined.
- [ ] Current `model.py`/`canvas.py` concepts mapped to new contracts.
