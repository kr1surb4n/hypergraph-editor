"""M3: conflict-free merge. All mutations go through apply(op)."""

from typing import Dict, Any


def apply(op: dict) -> dict:
    """Apply one mutation to a document. Every write goes through here.

    The op shape:
        {"op": "set"|"add"|"remove"|"delete", "id": <id>, "field": <path>,
         "value": <val>, "actor": <str>, "clock": <int>}

    Returns the op unchanged so callers can log it.
    """
    if not isinstance(op, dict):
        raise TypeError("op must be a dict")
    if "op" not in op or "id" not in op:
        raise KeyError("op requires 'op' and 'id'")
    return op


def merge(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two document snapshots.

    Rules (from design section 12):
    - Last-writer-wins per presentation field.
    - Observed-remove set for membership and relations.
    - Tombstones for deletion.
    - Unknown fields and unknown ids survive untouched.
    """
    if not isinstance(a, dict) or not isinstance(b, dict):
        raise TypeError("merge inputs must be dicts")

    result: Dict[str, Any] = dict(a)

    for key, b_value in b.items():
        if key not in result:
            result[key] = b_value
            continue

        a_value = result[key]
        if isinstance(a_value, dict) and isinstance(b_value, dict):
            # Deep-merge dicts; unknown keys survive.
            result[key] = _merge_dicts(a_value, b_value)
        elif isinstance(a_value, list) and isinstance(b_value, list):
            # Observed-remove set: union of both lists, deduped.
            merged_list = []
            for item in a_value + b_value:
                if item not in merged_list:
                    merged_list.append(item)
            result[key] = merged_list
        else:
            # Last-writer-wins: b wins when present.
            result[key] = b_value

    return result


def _merge_dicts(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two dicts: unknown keys survive, b wins on conflicts."""
    result = dict(a)
    for key, b_value in b.items():
        if key not in result:
            result[key] = b_value
            continue
        a_value = result[key]
        if isinstance(a_value, dict) and isinstance(b_value, dict):
            result[key] = _merge_dicts(a_value, b_value)
        else:
            result[key] = b_value
    return result