# Step 2 — Unified Command/Control System

**Goal:** make every mutation explicit, testable, auditable, and undo/redo-ready.

## 2.1 Command model

### Instructions
1. Define a **Command** contract (name, target refs, payload, metadata, preconditions).
2. Define a **CommandResult** contract (success/failure, applied changes/events, emitted follow-up commands if any, user-facing errors).
3. Define a **CommandContext** (workspace/canvas state access, policy/mutability checks, clock/actor metadata, transaction scope).
4. Require that UI handlers and representation actions **dispatch commands**; they do not mutate core state directly.
5. Keep commands small and composable; complex gestures may produce a transaction or a sequence.

### Verification
- Move, resize, edit data, change representation, create proxy, enable read-write, and make-real-copy can all be expressed as commands.

## 2.2 Dispatcher and policies

### Instructions
1. Design a central **dispatcher/controller** responsible for:
   - validating command shape/targets;
   - checking mutability/overlay policies;
   - applying state changes through approved state APIs;
   - recording history;
   - notifying views/subscribers;
   - scheduling persistence (policy-driven, not ad hoc in every handler).
2. Define policy modules (separate from rendering):
   - data read-only/read-write policy;
   - source location immutability for virtual-canvas;
   - object location change permissions/special commands;
   - representation-specific action policy.
3. Make policy decisions visible in command results/errors.

### Verification
- A blocked action (e.g. editing linked read-only data) fails consistently with a clear reason.
- UI code does not contain business rules for mutability.

## 2.3 Undo/redo and history

### Instructions
1. Define history as command/operation records with enough information to undo/redo safely.
2. Choose and document an approach:
   - **inverse commands** (preferred where semantics are clear), and/or
   - **state patches/snapshots** (for complex operations), with care for memory/performance.
3. Specify undo boundaries:
   - local view changes (position, representation, presentation) — usually undoable;
   - shared data changes — undoable when applied through commands;
   - external side effects (filesystem move/copy, running processes) — require explicit compensation strategy or be excluded/handled specially.
4. Define history scope (per canvas, per workspace, or configurable) and how cross-canvas commands are recorded.
5. Integrate with persistence: autosave/checkpoints must not corrupt undo/redo semantics.

### Verification
- Every user-visible reversible action lists its undo behavior.
- External/non-reversible actions are explicitly marked and confirmed.

## 2.4 Transactions and batching

### Instructions
1. Support grouping related changes (e.g. drag gesture end, multi-select move, create portal + place proxies).
2. Define transaction rules: atomic apply, single history entry where appropriate, rollback on failure.
3. Avoid long-running transactions around UI rendering.

### Verification
- A multi-step user action appears as one undoable unit when appropriate.

## 2.5 Event/notification model

### Instructions
1. Define state-change events emitted after successful commands (or observable state snapshots).
2. Keep rendering subscribed to state/events; do not let views infer changes by poking internals.
3. Coalesce frequent updates (drag/resize) to avoid redraw storms; commit final command on gesture end.

### Verification
- The infinite canvas can redraw from state/events without hidden coupling to DPG item tags.

## 2.6 Migration from current patterns

### Instructions
1. Map current `editor/actions.py` functions to future commands.
2. Map direct mutations in `editor/window.py` handlers (drag release, resize, note edit, container/tab management) to commands.
3. Evaluate `hypergraph_easy/merge.py`:
   - decide whether to reuse its op/stamp concepts, adapt them, or replace them;
   - do not keep two competing mutation systems without a bridge plan.
4. Define a temporary adapter layer if old code must coexist during strangler migration.

### Verification
- There is a written mapping table: old behavior → new command/policy/history treatment.

## 2.7 Checklist — Step 2 complete

- [ ] Command/Result/Context contracts defined.
- [ ] Dispatcher responsibilities defined.
- [ ] Mutability/policy modules defined.
- [ ] Undo/redo strategy and boundaries defined.
- [ ] External side-effect compensation policy defined.
- [ ] Transaction/batching rules defined.
- [ ] Event/notification model defined.
- [ ] Migration mapping from current actions/handlers/merge drafted.
