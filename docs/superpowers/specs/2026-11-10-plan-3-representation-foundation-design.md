# Plan 3 — Representation System Foundation (Thin Slice) Design

**Date:** 2026-11-10  
**Status:** Draft for approval  
**Branch:** `secondary-main` (`main` left clean until redesign merge)  
**Builds on:** Plan 1 `workspace_core` (commands/dispatcher/policies/history), Plan 2 `workspace_shell_dpg` (drawlist camera/scene/hittest/gestures/adapter)  
**Spec:** `docs/superpowers/specs/redesign/step-03-representation-system.md` (Step 3)

## Intent and why

Make the new drawlist shell extensible by introducing a representation system: objects can be shown and operated through pluggable representations chosen via context menu, with actions routed through the existing `workspace_core` command seam. Plan 2 proved the canvas/interaction loop but renders every card generically and has placeholder menus; Plan 3 establishes the contracts so richer, file/filesystem-first representations can be added incrementally without hardcoding UI behavior.

## Goals

- Define a **toolkit-neutral representation contract** (metadata/capability, render/view-model contribution, action descriptors, settings hook) suitable for `workspace_shell_dpg`.
- Define a **representation registry** with deterministic resolution and precedence (explicit user choice > context/default mapping > fallback).
- Map representation/menu actions to **`workspace_core` commands** dispatched through `Dispatcher` (no direct core mutation in UI handlers), respecting policy boundaries.
- Replace the placeholder right-click menu with a **menu model built from registry/object actions** and rendered by the DPG adapter (“Represent as…” submenu, object actions, inspect).
- Prove the system with **minimal representations** in the demo shell: **Fallback/card** and **Virtual note** (in-memory demo objects), including switching representation as a view-local command.

## Non-goals / anti-goals

- **Not in this slice:** real filesystem object loading, file contents/text preview, image display, properties/attributes from disk, portal/canvas projection rendering, persistence/migration, named relations, drag/drop file operations. These follow as “full” increments on the same foundation.
- **No `node_editor` / legacy editor coupling.** No direct state mutation bypassing `Dispatcher` for committed changes.
- **No premature plugin loading system** (dynamic discovery/modules) unless trivial; static registration is sufficient for the foundation.

## Constraints

- Work on `secondary-main`; keep `main` clean. TDD for pure logic; DPG adapter remains thin and manual-smoke only where headless is not possible.
- Reuse Plan 1 command/dispatcher/history/policy seams. Committed view changes (e.g. change representation, selection-relevant state if modeled as command) flow through commands; transient interaction stays transient.
- Contracts should be UI-toolkit-neutral where practical so the DPG adapter is a consumer, not the owner of meaning.

## Approaches considered

1. **Thin foundation first (chosen):** contracts/registry/menu/actions proven in the demo shell with fallback + virtual note; real filesystem representations later. Fast, low risk, validates seams.
2. **Full initial set up front:** all step-03 initial representations with real file reads/gating now. Larger, riskier scope.
3. **Hybrid:** foundation plus one real filesystem representation as proof. Middle ground, but adds file-loading complexity early.

**Choice:** #1, per user direction (“start with thin, and go to full”).

## Design (how)

### 1) Core contracts (toolkit-neutral, pure-Python)
Add a small representation module (e.g. `workspace_core.representations` or a focused package module; exact placement decided in plan) defining:
- **RepresentationSpec/contract:** stable `id`, `label`, applicability/capability check for an object context, default/priority hints, render/view-model data needed by the shell (label/content hints, kind), and action descriptors. Keep rendering instructions data-oriented (no DPG types).
- **ActionDescriptor:** `id`, `label`, optional enabled predicate context, and a command factory (or command template) producing `workspace_core.commands.Command`. “Represent as” produces a view-local, reversible command (e.g. `set_representation`) carrying `placement_id` and `representation_id`.
- **Registry:** register specs, list applicable representations for an object, resolve default by precedence, lookup by id. Deterministic and unit-testable.

### 2) Scene/shell integration
- Extend `SceneCard` (or associated view state) with `representation_id` and minimal representation-local view data/settings as needed (namespaced/simple). Default representation resolved via registry for demo objects.
- Add a command-applied path in the shell state/dispatcher integration for `set_representation` (and any thin-slice actions added) so committed changes go through `Dispatcher`; update card state on successful apply.
- Keep `render`/adapter consuming representation-provided view data (label/kind/content hints) rather than hardcoded per-kind branches where possible.

### 3) Context menu and actions
- Build a **menu model** (pure data: sections/items/submenus, “Represent as…” populated from registry for the target, object actions like Inspect) from registry + target object + policy/mutability context.
- DPG adapter renders the menu model into a popup (replacing the current placeholder). Right-click on a card targets that object; right-click on empty canvas can show canvas actions later (minimal now).
- **Inspect** (thin): show a simple read-only info surface (e.g. popup/text with id, kind, representation, position/label) via adapter, sourced from model data; no file metadata yet.

### 4) Initial representations (thin)
- **Fallback/card:** applicable to any object; renders current generic card appearance/label.
- **Virtual note:** applicable to note-kind demo objects (or explicitly creatable in demo scene); demonstrates a distinct representation and “Represent as” switching. Content is in-memory/view-local for this slice.

### 5) Testing
- Unit tests for registry resolution/precedence, applicability, action→command factories, and `set_representation` command application/history. 
- Adapter/DPG behavior remains manual-smoke (display required) except any pure helpers extracted.

## What’s left to the builder (planning/implementation detail)

- Exact module/file layout (`workspace_core` vs `workspace_shell_dpg` split) consistent with dependency direction and existing structure.
- Precise command names/payload schemas and any policy hooks needed for view-local representation changes.
- Demo scene composition to showcase fallback + virtual note and switching.
- Whether to include a minimal “change label/content” note action in this slice or defer to the full increment (default: defer unless trivial and command-backed).

## Full increment (follow-on)

After approval/execution of this thin slice, extend to real filesystem-backed objects and the initial step-03 set: path/name, text preview, image display, properties/attributes (read-only first, gated edits later), canvas/portal placeholder, with file loading, safe read policies, and richer inspect/properties.
