import pytest

from workspace_core.commands import Command, CommandScope
from workspace_core.representations import (
    ActionDescriptor,
    RepresentationContext,
    RepresentationRegistry,
    RepresentationSpec,
)


# Check that the registry lists applicable representations and resolves a deterministic default.
def test_registry_resolves_applicable_and_default_deterministically():
    reg = RepresentationRegistry()
    fallback = RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True, priority=0)
    note = RepresentationSpec(id="virtual_note", label="Virtual note", applicable=lambda obj: getattr(obj, "kind", None) == "note", priority=10)
    reg.register(fallback)
    reg.register(note)
    obj = type("O", (), {"kind": "note"})()
    ids = [s.id for s in reg.applicable_for(obj)]
    assert "virtual_note" in ids and "fallback" in ids
    assert reg.resolve_default(obj).id == "virtual_note"
    assert reg.resolve_default(type("O", (), {"kind": "other"})()).id == "fallback"


# Check that the set_representation factory builds a view-local reversible command.
def test_set_representation_action_produces_view_local_reversible_command():
    reg = RepresentationRegistry()
    fallback = RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True)
    reg.register(fallback)
    cmd = reg.set_representation_command(placement_id="p1", representation_id="fallback")
    assert cmd.name == "set_representation" and cmd.scope == CommandScope.VIEW_LOCAL and cmd.reversible is True
    assert cmd.payload == {"placement_id": "p1", "representation_id": "fallback"}


# Check that applicable representations come back with the most preferred one first.
def test_applicable_representations_are_ordered_by_priority():
    reg = RepresentationRegistry()
    reg.register(RepresentationSpec(id="first", label="First", applicable=lambda obj: True, priority=0))
    reg.register(RepresentationSpec(id="second", label="Second", applicable=lambda obj: True, priority=5))

    ids = [spec.id for spec in reg.applicable_for(type("O", (), {})())]

    assert ids == ["second", "first"]


# Check that an explicit representation choice beats the context default and the priority ranking.
def test_explicit_choice_wins_over_context_default_and_priority():
    reg = RepresentationRegistry()
    reg.register(RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True, priority=0))
    reg.register(RepresentationSpec(id="virtual_note", label="Virtual note", applicable=lambda obj: True, priority=10))
    reg.set_context_default("note", "virtual_note")
    obj = type("O", (), {"kind": "note"})()

    assert reg.resolve_default(obj, explicit_id="fallback").id == "fallback"


# Check that the context default beats the plain priority ranking.
def test_context_default_beats_priority_ranking():
    reg = RepresentationRegistry()
    reg.register(RepresentationSpec(id="virtual_note", label="Virtual note", applicable=lambda obj: True, priority=10))
    reg.register(RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True, priority=0))
    reg.set_context_default("note", "fallback")
    obj = type("O", (), {"kind": "note"})()

    assert reg.resolve_default(obj).id == "fallback"


# Check that the flagged fallback representation is only used when no other representation applies.
def test_flagged_fallback_is_used_only_when_nothing_else_applies():
    reg = RepresentationRegistry()
    reg.register(RepresentationSpec(id="fallback", label="Card", applicable=lambda obj: True, is_fallback=True))
    reg.register(RepresentationSpec(id="text_preview", label="Text preview", applicable=lambda obj: getattr(obj, "kind", None) == "note", priority=5))

    note = type("O", (), {"kind": "note"})()
    other = type("O", (), {"kind": "other"})()

    assert reg.resolve_default(note).id == "text_preview"
    assert reg.resolve_default(other).id == "fallback"


# Check that an explicit context supplies the kind used to look up the context default.
def test_explicit_context_kind_drives_context_default():
    reg = RepresentationRegistry()
    reg.register(RepresentationSpec(id="virtual_note", label="Virtual note", applicable=lambda obj: True))
    reg.set_context_default("note", "virtual_note")
    context = RepresentationContext(obj=type("O", (), {"kind": "other"})(), kind="note")

    assert reg.resolve_default(context).id == "virtual_note"


# Check that an action descriptor builds its command and reports whether it is enabled.
def test_action_descriptor_builds_command_and_reports_enabled_state():
    seen = []

    def factory(**kwargs):
        seen.append(kwargs)
        return Command(name="inspect", scope=CommandScope.VIEW_LOCAL, reversible=False, payload={})

    action = ActionDescriptor(
        id="inspect",
        label="Inspect",
        command_factory=factory,
        enabled=lambda obj: getattr(obj, "kind", None) == "note",
    )

    cmd = action.build_command(placement_id="p1")

    assert cmd.name == "inspect"
    assert seen == [{"placement_id": "p1"}]
    assert action.is_enabled(type("O", (), {"kind": "note"})()) is True
    assert action.is_enabled(type("O", (), {"kind": "other"})()) is False


# Check that a "represent as" action produces the same set_representation command as the registry factory.
def test_represent_as_action_produces_set_representation_command():
    reg = RepresentationRegistry()
    reg.register(RepresentationSpec(id="virtual_note", label="Virtual note", applicable=lambda obj: True))

    action = reg.represent_as_action(placement_id="p1", representation_id="virtual_note")
    cmd = action.build_command()

    assert cmd.name == "set_representation"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.payload == {"placement_id": "p1", "representation_id": "virtual_note"}
    assert action.label == "Represent as Virtual note"


# Check that an unknown representation id is reported instead of silently ignored.
def test_registry_reports_unknown_representation_id():
    reg = RepresentationRegistry()

    with pytest.raises(KeyError):
        reg.get("nope")


# Check that a representation spec without an id is refused.
def test_registry_refuses_spec_without_id():
    reg = RepresentationRegistry()

    with pytest.raises(ValueError):
        reg.register(RepresentationSpec(id="", label="Nameless"))
