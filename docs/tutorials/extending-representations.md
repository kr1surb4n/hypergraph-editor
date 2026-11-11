# Extending the editor/shell with a new representation

**Scope:** the Plan 3 thin slice on branch `secondary-main` — the toolkit-neutral
representation contracts, the `Represent as...` context menu, the drawlist shell, and
`.canvas` persistence for durable notes.

**Audience:** someone who wants to add one more representation to the new drawlist shell
(a file preview, a task list, a path/name view) without touching the legacy editor.

**Result:** you will have added a representation that shows up in the right-click menu,
switches through a `workspace_core` command, renders its own view hints, and survives a
restart through the `.canvas` sidecar.

---

## 0. The map: where every piece lives

| Concern | File | Symbol |
|---|---|---|
| Representation contract | `hypergraph-easy-library/src/workspace_core/representations.py` | `RepresentationSpec`, `ActionDescriptor`, `RepresentationContext`, `RepresentationRegistry` |
| The switch command factory | `hypergraph-easy-library/src/workspace_core/representations.py` | `set_representation_command()` |
| Command plumbing | `hypergraph-easy-library/src/workspace_core/commands.py`, `dispatcher.py`, `policies.py`, `history.py` | `Command`, `CommandScope`, `Dispatcher`, `can_apply`, `History` |
| The two shipped representations | `hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py` | `FALLBACK_SPEC`, `VIRTUAL_NOTE_SPEC`, `default_registry()` |
| The context menu model | `hypergraph-easy-library/src/workspace_shell_dpg/menu.py` | `build_context_menu()`, `current_representation_id()`, `inspect_command()` |
| Scene state (what the shell draws) | `hypergraph-easy-library/src/workspace_shell_dpg/scene.py` | `SceneCard`, `Scene.durable_cards()` |
| Command application | `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` | `SceneState._apply_command()` |
| Drawing and the DPG popup | `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` | `render()`, `main()`, `run_action()`, `show_menu()` |
| Durable storage | `hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` | `save_shell_canvas()`, `load_shell_canvas()` |
| Tests that pin all of it | `hypergraph-easy-library/tests/unit/test_workspace_core_representations.py`, `tests/unit/test_workspace_shell_dpg_representations.py`, `tests/unit/test_workspace_shell_dpg_persistence.py` | — |

Two rules run through the whole design:

1. **Meaning lives in pure modules.** `workspace_core.representations`,
   `workspace_shell_dpg.menu`, `workspace_shell_dpg.representation_defaults`, and
   `workspace_shell_dpg.persistence` must not import `dearpygui`. DearPyGUI only
   *renders* data they produce.
2. **One mutation path.** A committed change goes through
   `Dispatcher.dispatch(command)`; UI handlers never assign to committed state
   directly. Only transient drag previews are allowed to change outside a command.

---

## 1. What already ships (read this first)

Two representations are already registered by
`hypergraph-easy-library/src/workspace_shell_dpg/representation_defaults.py`:

- **`fallback`** (`FALLBACK_SPEC`) — the plain card look. `is_fallback=True`,
  `priority=0`, applies to everything.
- **`virtual_note`** (`VIRTUAL_NOTE_SPEC`) — the note look. `priority=10`,
  `view_kind="note"`, `content_hint="note_text"`, and it applies only to durable
  note cards (`kind == "note"` **and** `ephemeral` is false).

```python
# Build a fresh registry that holds the representations the demo shell ships with.
def default_registry() -> RepresentationRegistry:
    registry = RepresentationRegistry()
    registry.register(FALLBACK_SPEC)
    registry.register(VIRTUAL_NOTE_SPEC)
    # Notes are drawn as virtual notes unless the user picks another representation.
    registry.set_context_default("note", "virtual_note")
    return registry
```

`RepresentationRegistry.resolve_default()` picks the representation in this order:

1. an **explicit** id, when that representation applies to the target;
2. the **context default** mapped to the target's kind (`set_context_default("note", "virtual_note")`);
3. the applicable representation with the **highest priority**;
4. the applicable representation flagged `is_fallback`;
5. nothing (`None`).

Passing an `explicit_id` that does not apply to the target raises
`ValueError("representation '<id>' does not apply to this target")`.

---

## 2. Define a `RepresentationSpec`

A spec is plain data. It says *what the representation is called*, *what it fits*, and
*what the shell needs to draw it* — never how to draw it.

```python
from workspace_core.representations import RepresentationSpec

TASK_SPEC = RepresentationSpec(
    id="task",                      # stable id; this is what gets persisted
    label="Task",                   # what the user sees in the menu
    applicable=_applies_to_durable_notes,
    priority=20,                    # higher wins over virtual_note (10)
    is_fallback=False,              # only the plain card look is a fallback
    view_kind="task",               # a data hint for the renderer
    content_hint="note_text",       # the card field the renderer should read
    actions=(toggle_done_action,),  # optional menu actions (see step 4)
)
```

Field notes:

- `applicable` is a predicate over the **target object** (a `SceneCard` in the shell),
  not over a context. `RepresentationContext` is unwrapped for you, so the predicate
  always receives the raw object.
- `priority` orders `registry.applicable_for(target)`. Equal priorities keep
  registration order, so the result is deterministic.
- `view_kind` and `content_hint` are *hints*, not toolkit types. The shell uses them to
  decide how to draw a card and which field holds the content.
- `id` is what lands in `.canvas`. Changing it changes how saved cards load back: a
  card whose stored id is unknown to the registry falls back to the registry default,
  because `current_representation_id()` only trusts ids the registry knows.

---

## 3. Register it

Registration is a one-liner, and it is the only place a new representation needs to be
mentioned:

```python
registry = RepresentationRegistry()
registry.register(FALLBACK_SPEC)
registry.register(VIRTUAL_NOTE_SPEC)
registry.register(TASK_SPEC)             # <- the new representation
registry.set_context_default("note", "virtual_note")
```

- `registry.register(spec)` returns the spec and replaces an earlier spec with the same id.
- `registry.get(id)` raises `KeyError("unknown representation id: ...")` for an unknown id.
- `registry.specs()` lists every registered spec in registration order.
- `registry.set_context_default(kind, representation_id)` changes which representation a
  *kind* gets by default. Set it to `"task"` if tasks should win over notes for `kind="note"`.

Nothing else in the shell needs to know your representation exists: the menu builder
asks the registry what applies, and the "Represent as..." submenu is generated from that
answer.

---

## 4. Actions become commands

Every user action a representation offers is an `ActionDescriptor`. An action knows how
to **build** a `workspace_core` command; it never performs the change itself.

```python
from workspace_core.commands import Command, CommandScope
from workspace_core.representations import ActionDescriptor

def build_toggle_command(**_kwargs) -> Command:
    return Command(
        name="set_task_done",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload={"placement_id": "n1", "done": True},
    )

toggle_done_action = ActionDescriptor(
    id="toggle_done",
    label="Toggle done",
    command_factory=build_toggle_command,
    enabled=lambda obj: getattr(obj, "kind", None) == "note",
)
```

(The full version of this action, wired to a real card, is in the worked example in
section 9.)

- `command_factory` must return a `Command`. The adapter calls
  `action.build_command()` and hands the result to `Dispatcher.dispatch()`.
- `enabled` is an optional predicate over the target object. The menu builder turns it
  into the greyed-out state of the entry.
- `scope` decides how the command is treated:
  - `VIEW_LOCAL` — local view state; undoable, and the `History` seam records it.
  - `SHARED_DATA` — shared data; `can_apply()` asks `state.can_write_shared_data(command)`
    first.
  - `FILESYSTEM` / `EXTERNAL_SIDE_EFFECT` — recorded, but never undoable.

`History` only puts a command on the undo stack when it is `reversible` **and** its scope
is `VIEW_LOCAL` or `SHARED_DATA`.

### The "Represent as..." entries are generated for you

You do **not** hand-write the switch entries. The registry builds them:

```python
action = registry.represent_as_action("n1", "virtual_note")
command = action.build_command()
# command.name == "set_representation"
# command.scope == CommandScope.VIEW_LOCAL
# command.reversible is True
# command.payload == {"placement_id": "n1", "representation_id": "virtual_note"}
```

`set_representation_command(placement_id, representation_id)` in
`workspace_core/representations.py` is the same factory as a module-level function; the
registry method just forwards to it.

### Actions that need to know their target

`RepresentationSpec.actions` is a **static** tuple, so a factory built there does not
know which card was clicked. Two supported routes:

- **Target-free action** — the command carries everything it needs. The snippet above
  hard-codes `placement_id="n1"`, so such an action only ever works for one placement;
  prefer the target-aware route for real work.
- **Target-aware action** — make the factory accept the target and pass it in from the
  adapter. In `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py`,
  `run_action()` currently calls `action.build_command()`; change that one line to
  `action.build_command(card)` and declare the factory as
  `def build_command(target=None, **_kwargs) -> Command:`. The menu builder already
  knows the target, so `enabled=` keeps working unchanged.

---

## 5. Menu items

`build_context_menu(target, registry)` in
`hypergraph-easy-library/src/workspace_shell_dpg/menu.py` is pure data in, pure data
out. It returns a `MenuModel` with two sections:

- **Representations** — the `Represent as...` entry, whose submenu holds one entry per
  applicable representation. The entry of the representation the card is currently drawn
  with is marked `checked=True`.
- **Actions** — the actions declared by the current representation, plus the always
  present `Inspect` entry.

So, for a note card that still carries the default `representation_id="fallback"`:

```
Representations
  Represent as...
    Virtual note
    Card              <- checked
Actions
  Inspect
```

(The DearPyGUI popup draws this flat: the `Represent as...` entry is a header line with
one button per representation underneath, followed by the action buttons. The model, not
the popup, defines the nesting.)

**Which entry is checked?** `current_representation_id(target, registry)` in `menu.py`
prefers the id the *card itself* carries, as long as the registry knows it. Only when
the card carries no known id does the registry default decide. So a fresh card is drawn
as a `Card` (the `SceneCard` default), and it becomes a `Virtual note` once the user
picks it — the registry's `set_context_default("note", "virtual_note")` is the fallback
for cards that have no choice yet, not a forced override.

To add your own menu entry, declare the action on the spec (step 4). If you need a
whole new *section* (for example a "Files" group), extend `build_context_menu()` in
`menu.py` — it is the only place menu structure is decided, and it stays toolkit-neutral.

`Inspect` is deliberately read-only: `inspect_command(placement_id)` builds a
`reversible=False` command, and the adapter shows a read-only info popup straight from
the card fields instead of dispatching it.

---

## 6. Apply the command: `SceneState`

Committed changes are applied by the shell state, which the `Dispatcher` calls:

```python
class SceneState:
    # Apply a supported command to the scene and report whether it was handled.
    def _apply_command(self, command) -> bool:
        ...
        if command.name == "set_representation":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            representation_id = payload.get("representation_id")
            # Leave the scene untouched when the payload does not name both a card and a representation.
            if placement_id is None or representation_id is None:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            card.representation_id = str(representation_id)
            return True
        return False
```

Rules this shows:

- **Return `True` only when the command was really applied.** A `False` return makes the
  dispatcher report `CommandResult(ok=False, reason="Unhandled command")` and leaves
  the scene untouched.
- **Validate the payload.** A missing key or an unknown placement must not half-apply.
- **Add your own command name here.** A new representation with its own action (say
  `set_task_done`) needs its own branch in `_apply_command`.

The whole round trip, as the adapter performs it:

```python
command = action.build_command()      # or action.build_command(card) for a target-aware action
result = dispatcher.dispatch(command)
if result.ok:
    persist_now()   # save the durable canvas
    redraw()        # draw the new look
```

`Dispatcher.dispatch()` runs `can_apply()` (the policy check) first, then
`state._apply_command(command)`, then records the command in `History` when the
dispatcher was built with one (`Dispatcher(SceneState(scene), history=History())`).

---

## 7. Reflect the view hints in the drawlist

The card carries the identity of the representation that draws it:

```python
@dataclass
class SceneCard:
    placement_id: str
    x: float
    y: float
    w: float
    h: float
    label: str = ""
    kind: str = ""
    selected: bool = False
    # Remember which representation draws this card; "fallback" is the plain generic card look.
    representation_id: str = "fallback"
    # Mark helper objects that are never written to disk; durable virtual notes leave this False.
    ephemeral: bool = False
    # Keep the note body of a virtual note; this text is saved for durable notes only.
    note_text: str = ""
```

### What the shell does today

`render()` in `hypergraph-easy-library/src/workspace_shell_dpg/adapter_dpg.py` draws every
card the same way — a rectangle plus the label text. It does **not** look at the
representation yet:

```python
# Redraw all scene cards onto the drawlist using the current camera transform.
def render(scene: Scene, camera: Camera, drawlist: str) -> None:
    ...
```

It has exactly one call site, the `redraw()` closure inside `main()`:

```python
    # Build the representation registry once for the session so menus and defaults stay stable.
    registry = default_registry()
    ...

    # Redraw the canvas contents after state or view changes.
    def redraw():
        render(scene, camera, "canvas_drawlist")
```

The registry is a local of `main()`, assigned before `redraw()` is defined, and it is also
kept in `state["registry"]` so the menu builder can reach it.

### The extension: three steps, all three needed

The spec's `view_kind` and `content_hint` are the seam for per-representation drawing.
Getting there is three small edits in `adapter_dpg.py`:

**Step 1 — accept the registry.** Widen the signature (keep the default so any other
caller still works):

```python
def render(scene: Scene, camera: Camera, drawlist: str, registry=None) -> None:
```

**Step 2 — thread it to the call site.** `redraw()` is what every redraw goes through, so
it is the place to pass the session registry:

```python
    # Redraw the canvas contents after state or view changes.
    def redraw():
        render(scene, camera, "canvas_drawlist", registry)
```

`registry` is already in scope here — it is the local of `main()` assigned by
`registry = default_registry()`. (`state["registry"]` is the same object if you prefer to
read it from the session state.)

**Step 3 — branch on the view hint.** Look the spec up safely and draw the content the
hint points at:

```python
def render(scene: Scene, camera: Camera, drawlist: str, registry=None) -> None:
    dpg.delete_item(drawlist, children_only=True)
    for card in scene.cards:
        x, y = scene.effective_position(card.placement_id)
        x1, y1 = camera.world_to_screen(x, y)
        x2, y2 = camera.world_to_screen(x + card.w, y + card.h)
        # Ask the registry which representation draws this card.
        # Look the id up safely: a saved card may carry an id the registry no longer knows.
        spec = next((s for s in registry.specs() if s.id == card.representation_id), None) if registry else None
        if spec is not None and spec.view_kind == "note":
            # The content hint names the card field that holds the body.
            body = getattr(card, spec.content_hint or "note_text", "")
            dpg.draw_text((x1 + 8, y1 + 24), body, color=(220, 220, 220, 255), size=13, parent=drawlist)
        ...
```

**Skip step 2 and nothing happens.** With the `registry=None` default in place, a call
site that does not pass the registry leaves `spec` as `None` for every card, so the branch
never fires and all cards keep the generic look. The guard is there to keep the function
callable without a registry; it is not a substitute for wiring one.

Two things to keep in mind:

- The renderer must stay a *consumer*: it reads `view_kind`/`content_hint` and card
  fields. It must not own the meaning of a representation.
- The current drawlist shell does not use node-editor widgets and must not: the new
  shell is a plain drawlist canvas, separate from the legacy `editor/` package. (The
  adapter does import `editor.entry.resolve_folder` for one thing only: working out
  which canvas folder to open. Keep your representation logic out of `editor/`.)

---

## 8. Persist durable state in `.canvas` (and skip ephemeral helpers)

`hypergraph-easy-library/src/workspace_shell_dpg/persistence.py` stores the shell
canvas in `.canvas/shell_canvas.json` inside the opened folder:

```json
{
  "version": 1,
  "cards": [
    {
      "kind": "note",
      "label": "Note",
      "note_text": "remember the milk",
      "placement_id": "n1",
      "representation_id": "virtual_note",
      "w": 160.0,
      "h": 80.0,
      "x": 10.0,
      "y": 20.0
    }
  ]
}
```

(The file is written with sorted keys and a two-space indent.)

- `save_shell_canvas(folder, scene)` writes the document **atomically** (temp file in the
  sidecar folder, then `os.replace`), so a crash cannot leave a half-written canvas.
- `load_shell_canvas(folder)` returns an empty `Scene` when there is no sidecar, and
  raises `ValueError` for a document whose `version` it does not understand.
- `initial_scene(folder)` in `adapter_dpg.py` merges the persisted cards onto the demo
  scene, persisted wins, matched by `placement_id`.

### Durable versus ephemeral

| | Durable virtual note | Ephemeral helper |
|---|---|---|
| `SceneCard.ephemeral` | `False` | `True` |
| In `Scene.durable_cards()` | yes | no |
| Written to `.canvas` | yes | **never** |
| Restored on load | yes | never — `_card_from_dict` refuses a record marked ephemeral |
| Fits `virtual_note` | yes | no — the spec skips ephemeral notes, so helpers stay on `fallback` |

The rule is simple: **set `ephemeral=False` for anything the user expects to find again
after a restart; leave it `True` for throwaway helpers.** Saving filters on that one
flag.

### Adding a durable field of your own

If your representation stores something new (a flag, a body of its own), three places
must agree:

1. `SceneCard` gets the field (with a default).
2. `persistence._card_to_dict()` writes it and `_card_from_dict()` reads it back.
3. `adapter_dpg.initial_scene()` copies it when it overlays a persisted card onto the
   demo card.

Miss the third one and the value is silently dropped at startup — the card loads, but
with the field reset.

---

## 9. Worked example: a "Task" representation for notes

One pass, end to end. Every step below is a small change to the thin slice.

**Step 1 — the spec.** New module
`hypergraph-easy-library/src/workspace_shell_dpg/representation_tasks.py`:

```python
# Representation for note cards that the user works as a task list.

from workspace_core.commands import Command, CommandScope
from workspace_core.representations import ActionDescriptor, RepresentationSpec


# Accept cards that are notes the user keeps on the canvas.
def _applies_to_durable_notes(obj) -> bool:
    if getattr(obj, "kind", None) != "note":
        return False
    # Throwaway helpers are never kept, so they are not tasks either.
    return not bool(getattr(obj, "ephemeral", False))


# Build the view-local command that marks one card as done or not done.
def build_task_done_command(target=None, **_kwargs) -> Command:
    # The card tells us whether the task is done right now.
    done = not bool(getattr(target, "task_done", False)) if target is not None else True
    return Command(
        name="set_task_done",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload={"placement_id": getattr(target, "placement_id", None), "done": done},
    )


# The action the menu shows for a task card.
TASK_DONE_ACTION = ActionDescriptor(
    id="toggle_done",
    label="Toggle done",
    command_factory=build_task_done_command,
    enabled=lambda obj: getattr(obj, "kind", None) == "note",
)


# The task look for note cards.
TASK_SPEC = RepresentationSpec(
    id="task",
    label="Task",
    applicable=_applies_to_durable_notes,
    priority=20,
    view_kind="task",
    content_hint="note_text",
    actions=(TASK_DONE_ACTION,),
)
```

**Step 2 — register it.** In `representation_defaults.py`:

```python
registry.register(TASK_SPEC)
```

**Step 3 — carry the new durable field.** In `scene.py`, add `task_done: bool = False`
to `SceneCard`.

**Step 4 — apply the command.** In `adapter_dpg.py`, add a branch to
`SceneState._apply_command()`:

```python
if command.name == "set_task_done":
    payload = command.payload or {}
    placement_id = payload.get("placement_id")
    if placement_id is None:
        return False
    card = self.scene.find_card(placement_id)
    if card is None:
        return False
    card.task_done = bool(payload.get("done"))
    return True
```

**Step 5 — let the action know its target.** In `adapter_dpg.run_action()`, change
`action.build_command()` to `action.build_command(card)`.

**Step 6 — draw it.** Do the §7 wiring first — accept the registry in `render()`, pass it
from the `redraw()` closure, look the spec up — and then branch on `view_kind == "task"`:
draw the note body (`content_hint`) and a done marker when `card.task_done` is true.

**Step 7 — persist it.** In `persistence.py`, write `"task_done": card.task_done` in
`_card_to_dict()` and read it back in `_card_from_dict()`; in `adapter_dpg.initial_scene()`,
copy `card.task_done` onto the demo card.

**Step 8 — test it.** Add a unit test next to the others (it reuses the `_find_item`
helper already defined in `tests/unit/test_workspace_shell_dpg_representations.py`):

```python
# Check that the task action flips the done flag of the card through the dispatcher.
def test_task_action_toggles_done_flag():
    card = SceneCard("n1", 0, 0, 100, 50, label="Task", kind="note", representation_id="task")
    scene = Scene(cards=[card])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    registry = default_registry()
    menu = build_context_menu(target=card, registry=registry)

    item = _find_item(menu, "Toggle done")
    result = dispatcher.dispatch(item.action.build_command(card))

    assert result.ok is True
    assert scene.card_by_id("n1").task_done is True
```

Now right-click a note card: `Represent as...` offers `Task`, `Virtual note`, and `Card`
(the submenu is ordered by priority). Picking `Task` dispatches `set_representation`, the
card redraws with the task look, and because the card is now drawn with the task
representation, its `Toggle done` action appears under **Actions**. Toggling it
dispatches `set_task_done`, and the flag survives a restart through
`.canvas/shell_canvas.json`.

---

## 10. Run the tests

```bash
cd hypergraph-easy-library
../.venv/bin/pytest tests/unit/test_workspace_core_representations.py \
                 tests/unit/test_workspace_shell_dpg_scene.py \
                 tests/unit/test_workspace_shell_dpg_representations.py \
                 tests/unit/test_workspace_shell_dpg_persistence.py -v
```

Pure logic (contracts, registry, menu model, command application, persistence) is
unit-tested and must stay that way. The DPG adapter is manual-smoke only, because it
needs a display:

```bash
cd hypergraph-easy-library && ../.venv/bin/python -m workspace_shell_dpg
```

Checklist for the smoke run: right-click a card, open `Represent as...`, switch
representation, open `Inspect`, restart and confirm the representation choice is still
there.

The full gate for the repository is `./tasks.sh test` from the repository root.

---

## 11. Rules to keep

- **Contracts stay pure.** No `dearpygui` import in `workspace_core.representations`,
  `workspace_shell_dpg.menu`, `workspace_shell_dpg.representation_defaults`, or
  `workspace_shell_dpg.persistence`.
- **One mutation path.** Committed changes go through `Dispatcher.dispatch()`; handlers
  may only touch transient preview state.
- **No node-editor APIs, no legacy coupling.** The new shell is a drawlist canvas;
  representation logic stays in `workspace_core`/`workspace_shell_dpg`.
- **Deterministic resolution.** Explicit choice > context default > priority >
  fallback. Keep `applicable_for()` and `resolve_default()` stable and unit-tested.
- **Durable versus ephemeral stays explicit.** Durable notes are written to `.canvas`;
  ephemeral helpers never are.
- **Plain-English comments** above every function and every non-obvious step.

---

## 12. Where to go next

The registry is the extension point; nothing in it hardcodes file types. The natural
follow-on representations are the ones named in
`docs/superpowers/specs/redesign/step-03-representation-system.md`:

- **Path / name** — the primary file-explorer identity view.
- **Text preview** — read-only file contents, loaded through a command with a policy gate.
- **Image display** — read-only rendering of image files.
- **Properties / attributes** — read-only file metadata first, editable later.
- **Canvas / portal placeholder** — a card that stands for another canvas.

Each one is the same shape as the worked example: a `RepresentationSpec`, a registration,
an optional action mapped to a command, a branch in `SceneState._apply_command()`, a
drawing branch in `render()`, and — when the object is durable — a field in the
`.canvas` document.
