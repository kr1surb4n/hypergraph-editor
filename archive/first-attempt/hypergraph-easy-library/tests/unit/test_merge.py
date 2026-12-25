"""Unit tier: M3 clock-ordered semantics. Covers R25 (apply validates and records who wrote what, when), R26 (the higher clock wins, ties break by actor), R27 (a tombstone deletes the element) and R28 (unknown keys survive and lists union without duplicates)."""

from copy import deepcopy

import pytest

from hypergraph_easy.merge import apply, merge


# R25: set writes a dot-path and records who wrote it, when.
def test_apply_set_records_clock_and_actor():
    doc = {"elements": {"e1": {"presentation": {"x": 0.0}}}}
    op = {"op": "set", "id": "e1", "field": "presentation.x", "value": 42.0, "actor": "u1", "clock": 3}
    assert apply(doc, op) is op
    assert doc["elements"]["e1"]["presentation"]["x"] == 42.0
    assert doc["_meta"]["e1.presentation.x"] == {"clock": 3, "actor": "u1"}


# R25: every malformed op is rejected, not silently ignored.
@pytest.mark.parametrize("op", [
    {"op": "move", "id": "e1", "field": "x", "value": 1, "actor": "a", "clock": 1},
    {"op": "set", "id": "e1", "field": "x", "value": 1, "actor": "a", "clock": "1"},
    {"op": "set", "id": "e1", "field": "x", "value": 1, "actor": 7, "clock": 1},
    {"op": "set", "id": "e1", "value": 1, "actor": "a", "clock": 1},
])
def test_apply_rejects_malformed_ops(op):
    with pytest.raises((KeyError, TypeError, ValueError)):
        apply({"elements": {}}, op)


# R25: add appends a member once.
def test_apply_add_dedupes_member():
    doc = {"elements": {"e1": {"members": ["a"]}}}
    add = {"op": "add", "id": "e1", "field": "members", "value": "b", "actor": "u1", "clock": 1}
    apply(doc, add)
    apply(doc, add)
    assert doc["elements"]["e1"]["members"] == ["a", "b"]


# R25: remove is deferred, not silently applied.
def test_apply_remove_is_deferred():
    doc = {"elements": {"e1": {"members": ["a"]}}}
    op = {"op": "remove", "id": "e1", "field": "members", "value": "a", "actor": "u1", "clock": 2}
    with pytest.raises(NotImplementedError):
        apply(doc, op)
    # The document is untouched when the op is refused.
    assert doc == {"elements": {"e1": {"members": ["a"]}}}


# R26: the higher clock wins, whichever side of the merge it sits on.
def test_merge_higher_clock_wins_both_ways():
    old = {"elements": {"e1": {"x": 1}}, "_meta": {"e1.x": {"clock": 4, "actor": "a"}}}
    new = {"elements": {"e1": {"x": 2}}, "_meta": {"e1.x": {"clock": 5, "actor": "a"}}}
    assert merge(old, new)["elements"]["e1"]["x"] == 2
    assert merge(new, old)["elements"]["e1"]["x"] == 2


# R26: equal clocks break the tie by actor, deterministically.
def test_merge_equal_clock_breaks_by_actor():
    a = {"elements": {"e1": {"x": 1}}, "_meta": {"e1.x": {"clock": 5, "actor": "alice"}}}
    b = {"elements": {"e1": {"x": 2}}, "_meta": {"e1.x": {"clock": 5, "actor": "bob"}}}
    assert merge(a, b)["elements"]["e1"]["x"] == 2
    assert merge(b, a)["elements"]["e1"]["x"] == 2


# R27: a tombstone deletes the element in both directions and is kept.
def test_merge_tombstone_deletes():
    live = {"elements": {"e1": {"x": 1}}, "_tombstones": []}
    dead = {"elements": {}, "_tombstones": ["e1"]}
    for merged in (merge(live, dead), merge(dead, live)):
        assert "e1" not in merged["elements"]
        assert "e1" in merged["_tombstones"]


# R27: delete removes the element and leaves a tombstone.
def test_apply_delete_leaves_tombstone():
    doc = {"elements": {"e1": {"x": 1}}}
    apply(doc, {"op": "delete", "id": "e1", "actor": "u1", "clock": 3})
    assert "e1" not in doc["elements"]
    assert doc["_tombstones"] == ["e1"]


# R28: unknown top-level keys survive, and members are a deduped union.
def test_merge_keeps_unknown_keys_and_unions_members():
    a = {"elements": {"e1": {"members": ["a", "b"]}}, "from_the_future": {"kept": True}}
    b = {"elements": {"e1": {"members": ["b", "c"]}}, "another_unknown": 1}
    merged = merge(a, b)
    assert merged["from_the_future"] == {"kept": True}
    assert merged["another_unknown"] == 1
    assert merged["elements"]["e1"]["members"] == ["a", "b", "c"]


# R26: merge never mutates either input, including nested lists and dicts.
def test_merge_does_not_mutate_inputs():
    a = {"elements": {"e1": {"presentation": {"x": 1.0}, "members": ["a"]}}, "_meta": {}}
    b = {"elements": {"e1": {"presentation": {"x": 2.0}, "members": ["b"]}}, "_meta": {}}
    before_a, before_b = deepcopy(a), deepcopy(b)
    merge(a, b)
    assert a == before_a and b == before_b
