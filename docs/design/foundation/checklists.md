# Redesign Master Checklists

Use these checklists to track completion. A step is done only when every applicable item is checked and verified.

## Global gates (apply to every implementation phase later)

- [ ] Relevant design doc/step approved before production code for that phase.
- [ ] Work done in a git repo; logical changes committed separately with conventional commit messages.
- [ ] No secrets/keys/tokens/generated artifacts committed.
- [ ] Tests added/updated as appropriate (TDD where practical); baseline recorded.
- [ ] `./tasks.sh test` or agreed test command passes for the scope of the change.
- [ ] State/log files updated as required by project workflow.
- [ ] Final answer/report archived via `~/.config/opencode/save-answer.sh` when applicable.

## Step 0 — Preparation
- [ ] Scope/non-goals confirmed.
- [ ] Old design docs reviewed and carry-overs mapped.
- [ ] File/filesystem-first foundation scope recorded.
- [ ] Current-state inventory completed.
- [ ] Preserve/replace/redesign map drafted.
- [ ] Baseline tests/status recorded.
- [ ] Glossary accepted.
- [ ] Aggregation principle accepted.

## Step 1 — Core contracts
- [ ] Identity/source/proxy/address contracts designed.
- [ ] Stable IDs/relative URIs/rename-repair/missing-unresolved-safe behavior carried over.
- [ ] Attribute components designed.
- [ ] Structure contracts designed.
- [ ] Overlay local/shared/mutability rules designed.
- [ ] Real-copy semantics designed.
- [ ] Serialization/versioning/migration contracts designed.
- [ ] No stale live sample persistence principle recorded.

## Step 2 — Command/control
- [ ] Command/Result/Context designed.
- [ ] Dispatcher and policies designed.
- [ ] Undo/redo strategy and boundaries designed (view-local vs shared-data/filesystem/external).
- [ ] External side effects/compensation policy designed.
- [ ] Filesystem mutation gating policy designed (explicit enablement + unpleasant gesture + confirmation/audit).
- [ ] Transactions/batching designed.
- [ ] Event/notification model designed.
- [ ] Current mutation paths mapped.

## Step 3 — Representation system
- [ ] Representation contract designed.
- [ ] Registry/resolution/precedence designed.
- [ ] Action descriptors and command mapping designed.
- [ ] Drag/drop action resolution designed.
- [ ] Context menu model designed.
- [ ] File/filesystem-first minimal representation set chosen (path/name, contents, image, attributes, note, portal/placeholder).
- [ ] Extension targets listed.

## Step 4 — Canvas/overlay model
- [ ] Canvas source vs projection designed.
- [ ] Enter and open-in-place designed.
- [ ] Virtual-canvas overlay/projection rules designed.
- [ ] Local grouping virtual-canvas (local-only, no reference/file backing, visual hide/show) designed.
- [ ] Proxy/reference placement designed.
- [ ] Broken references keep safe state / never delete data; deduplication/nesting/cycles designed.

## Step 5 — Infinite canvas renderer
- [ ] Renderer/shell boundary designed.
- [ ] World/screen transform and camera controls designed.
- [ ] Hit-testing, z-order, portal routing designed.
- [ ] Selection model designed.
- [ ] Gesture-to-command lifecycle designed.
- [ ] Text/widget overlay strategy designed.
- [ ] Portal rendering strategy designed.

## Step 6 — Persistence/migration
- [ ] Shared vs local persistence boundaries designed.
- [ ] File authority rules designed.
- [ ] No-write-until-first-change/autosave policy decided.
- [ ] Versioned JSON/sidecar format, atomic writes, unknown-field preservation designed.
- [ ] No stale live sample persistence rule designed.
- [ ] `.canvas/canvas.json` migration mapping drafted.
- [ ] Non-destructive migration plan designed.
- [ ] Filesystem listing carry-over rules designed.
- [ ] Undo persistence decision documented.

## Step 7 — Feature slices
- [ ] Slice A (canvas shell + basic objects) scoped.
- [ ] Slice B (file/filesystem-first extensible representations) scoped.
- [ ] Slice C (references/proxies + overlay mutability) scoped.
- [ ] Slice D (portals + navigation + local grouping virtual-canvas as needed) scoped.
- [ ] Slice E (named relations) scoped; ancestor/plateau relation-source behavior explicitly decided.
- [ ] Slice F (file-explorer operations, explicitly gated) scoped.
- [ ] Slice dependencies and coexistence/fallbacks documented.

## Step 8 — Extensibility/dogfooding
- [ ] Extension surfaces designed.
- [ ] Target code organization documented.
- [ ] Dogfood artifacts identified.
- [ ] Incremental dogfooding milestones identified.

## Final readiness checklist (before first implementation PR/commit series)

- [ ] All step docs reviewed by project owner.
- [ ] Open decisions in `00-overview.md` resolved or explicitly deferred.
- [ ] First implementation slice selected (recommended: Step 1+2 minimal contracts/command seam, then Step 5/Slice A spike-quality path under new core).
- [ ] Implementation plan written (`writing-plans`) for the selected slice.
- [ ] Migration/coexistence strategy accepted.
- [ ] Success criteria for the first slice are measurable.
