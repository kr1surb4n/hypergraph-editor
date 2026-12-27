"""Undo and redo in the core, tried on a tiny state that knows nothing about canvases."""

from workspace_core.commands import Command, CommandResult, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History


# The smallest state that supports undo: one number.
class Counter:
    def __init__(self):
        self.value = 0

    def can_write_shared_data(self, command):
        return True

    def capture(self):
        return self.value

    def restore(self, captured):
        self.value = captured

    def change_since(self, captured):
        return (captured, self.value)

    def merge_changes(self, first, second):
        return (first[0], second[1])

    def undo_change(self, change):
        self.value = change[0]
        return CommandResult(ok=True)

    def redo_change(self, change):
        self.value = change[1]
        return CommandResult(ok=True)

    def _apply_command(self, command):
        self.value += command.payload
        if command.name == "half_done":
            return CommandResult(ok=False, reason="stopped halfway")
        if command.name == "crash":
            raise RuntimeError("boom")
        return True


# Build a command that adds a number, optionally as part of one long gesture.
def add(amount, name="add", key=None, scope=CommandScope.VIEW_LOCAL):
    return Command(name=name, scope=scope, reversible=True, payload=amount, coalesce_key=key)


# Give back a dispatcher with a history, and its state.
def fresh():
    state = Counter()
    return Dispatcher(state, history=History()), state


# Undo goes back one step at a time and redo goes forward again.
def test_undo_and_redo_walk_through_the_steps():
    dispatcher, state = fresh()
    dispatcher.dispatch(add(1))
    dispatcher.dispatch(add(10))
    assert dispatcher.undo().ok and state.value == 1
    assert dispatcher.undo().ok and state.value == 0
    assert dispatcher.redo().ok and state.value == 1
    assert dispatcher.redo().ok and state.value == 11


# With nothing to undo or redo, say so instead of pretending.
def test_empty_history_says_so():
    dispatcher, _state = fresh()
    assert dispatcher.undo().reason == "Nothing to undo"
    assert dispatcher.redo().reason == "Nothing to redo"


# A new change after an undo starts a new future.
def test_new_change_forgets_the_undone_future():
    dispatcher, state = fresh()
    dispatcher.dispatch(add(1))
    dispatcher.undo()
    dispatcher.dispatch(add(5))
    assert not dispatcher.redo().ok
    assert state.value == 5


# Many small steps of one gesture are one undo.
def test_steps_of_one_gesture_undo_together():
    dispatcher, state = fresh()
    dispatcher.dispatch(add(1))
    for _ in range(4):
        dispatcher.dispatch(add(2, key="zoom:p1"))
    dispatcher.undo()
    assert state.value == 1


# A gesture that was undone must not swallow the next one with the same name.
def test_gesture_after_undo_stands_alone():
    dispatcher, state = fresh()
    dispatcher.dispatch(add(2, key="zoom:p1"))
    dispatcher.dispatch(add(1))
    dispatcher.undo()
    dispatcher.dispatch(add(4, key="zoom:p1"))
    dispatcher.undo()
    assert state.value == 2


# A command that fails halfway leaves the state as it was.
def test_failed_command_changes_nothing():
    dispatcher, state = fresh()
    result = dispatcher.dispatch(add(7, name="half_done"))
    assert (result.ok, result.reason, state.value) == (False, "stopped halfway", 0)
    result = dispatcher.dispatch(add(7, name="crash"))
    assert (result.ok, state.value) == (False, 0)
    assert "boom" in result.reason
    assert not dispatcher.undo().ok


# A state that knows no file lock never lets a file command through.
def test_file_commands_need_a_state_with_a_lock():
    dispatcher, state = fresh()
    result = dispatcher.dispatch(add(3, scope=CommandScope.FILESYSTEM))
    assert not result.ok and "locked" in result.reason
    assert state.value == 0


# Effects outside the program and its files are never offered as undoable.
def test_outside_effects_are_not_undoable():
    dispatcher, state = fresh()
    dispatcher.dispatch(add(3, scope=CommandScope.EXTERNAL_SIDE_EFFECT))
    assert not dispatcher.undo().ok
    assert state.value == 3


# When the state refuses an undo, the step stays available.
def test_refused_undo_keeps_the_step(monkeypatch):
    dispatcher, state = fresh()
    dispatcher.dispatch(add(3))
    monkeypatch.setattr(state, "undo_change", lambda change: CommandResult(ok=False, reason="changed elsewhere"))
    assert dispatcher.undo().reason == "changed elsewhere"
    monkeypatch.undo()
    assert dispatcher.undo().ok and state.value == 0
