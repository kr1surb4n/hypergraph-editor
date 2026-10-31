import pytest
from hypergraph_easy.merge import apply, merge

def test_apply_mutation_returns_operation():
    op = {"op": "set", "id": "e1", "field": "presentation.x", "value": 42.0, "actor": "user", "clock": 1}
    result = apply(op)
    assert result["op"] == "set"

def test_merge_last_writer_wins():
    a = {"elements": {"e1": {"presentation": {"x": 10}}}}
    b = {"elements": {"e1": {"presentation": {"x": 42}}}}
    merged = merge(a, b)
    assert merged["elements"]["e1"]["presentation"]["x"] == 42
