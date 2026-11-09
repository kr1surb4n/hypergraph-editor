# Step 3 — Representation System (Extensible Views + Actions)

**Goal:** let any object be shown and operated through pluggable representations.

## 3.1 Representation contract

### Instructions
Define a **Representation** contract with separate responsibilities:
1. **Identity/capability metadata:** id, label, supported object kinds/data types, priority/applicability rules.
2. **View model/render adapter:** produces drawable content/overlay instructions for the canvas or side panel; does not own global UI state.
3. **Interaction/action map:** declares supported actions and input bindings (context menu items, click, double-click, drag, keyboard, hover) in a UI-toolkit-neutral form where possible.
4. **Settings schema:** representation-local settings (namespaced, serializable).
5. **Lifecycle hooks (optional):** mount/unmount/focus/blur for stateful representations (editors, running tasks), with strict cleanup rules.

### Verification
- The same object can expose multiple applicable representations.
- “Node/graph” can be implemented as a representation, not a core requirement.

## 3.2 Representation registry

### Instructions
1. Design a **registry** that:
   - registers representations by id;
   - resolves applicable representations for an object/context;
   - selects default representation by rule/policy/user preference;
   - allows extension modules/plugins to register without modifying core switch statements.
2. Define precedence: explicit user choice > context-specific default > type/default mapping > fallback.
3. Keep registration deterministic and testable.

### Verification
- Adding a new representation requires registration and implementation, not edits to core renderer dispatch logic (except initial bootstrapping).

## 3.3 Representation actions and commands

### Instructions
1. Every representation action must map to a **command** (or command sequence/transaction) through the dispatcher.
2. Design action descriptors:
   - id, label, icon/key hint (optional),
   - enabled/visible predicate based on object + representation + mutability policy,
   - input gesture(s),
   - command factory.
3. Standardize common actions where sensible (`represent_as`, `open_in_place`, `enter`, `enable_read_write`, `make_real_copy`, `show_properties`), but allow representation-specific actions (run/stop, edit EXIF, view bytes).
4. For drag/drop across canvases, define an action resolution step:
   - source representation + target context + modifiers/policy => move/copy/link/special command.

### Verification
- A `filepath` representation can offer move/copy/link from the same drag gesture according to policy/UI choice.
- No representation bypasses mutability or persistence rules.

## 3.4 Right-click/context menu design

### Instructions
1. Define a context-menu builder that collects:
   - object-level actions,
   - representation actions,
   - “Represent as…” submenu from registry,
   - canvas/background actions when no object is targeted.
2. Make menu contents policy-aware (hide/disable with reason where useful).
3. Keep DPG menu rendering as a shell concern; menu model comes from core/representation system.

### Verification
- Right-click behavior is consistent across canvas, portal, and different representations.

## 3.5 Initial representation set (foundation scope — file/filesystem-first)

### Instructions
Plan minimal representations to prove the system; keep the app small and focus on files/filesystem first:
1. **Fallback/card** — generic label/type/status.
2. **Path/name** — show file path and/or filename (primary file-explorer identity view).
3. **File contents/text preview** — read/show text content where appropriate, through controlled command/policy paths.
4. **Image display** — display image files (read-only view first).
5. **Properties/attributes** — read filesystem/object attributes and information (size, times, type, permissions/metadata as available); editable metadata is a later, explicitly gated capability.
6. **Canvas/portal placeholder** — indicates a canvas/projection and supports open-in-place/enter actions.
7. **Virtual note** — canvas-local note (not a filesystem file), editable through commands.

Document future representations (hex/bytes, EXIF editor, code editor, runner/output, graph/relation views) as extension targets. The registry must not hardcode file types in core.

### Verification
- Foundation proves extensibility without delivering every editor.
- File/path/name/contents/image/attributes needs are covered by planned representations.

## 3.6 Checklist — Step 3 complete

- [ ] Representation contract defined (metadata, view, actions, settings, lifecycle).
- [ ] Registry/resolution/precedence defined.
- [ ] Action-to-command mapping defined.
- [ ] Drag/drop action resolution defined.
- [ ] Context menu model defined.
- [ ] Minimal foundation representation set identified.
- [ ] Future extension targets documented.
