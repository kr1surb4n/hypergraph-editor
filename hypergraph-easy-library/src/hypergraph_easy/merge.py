"""M3: clock-ordered apply and merge.

R25: every mutation goes through apply(op), which records who wrote what, when.
R26: merging picks the side with the greater (clock, actor) for each field.
R27: a tombstone deletes an element and is kept so the deletion travels.
R28: unknown keys survive and lists union without duplicates.

Membership removal is represented by an element tombstone in this pass;
wiring every canvas write through apply is the next M3 task.
"""

from copy import deepcopy
from typing import Any, Dict

# The only operations this pass understands.
OPS = ("set", "add", "remove", "delete")


# Check one op and return it unchanged when it is well formed.
def _validated(op: dict) -> dict:
    if not isinstance(op, dict):
        raise TypeError("op must be a dict")
    kind = op.get("op")
    if kind not in OPS:
        raise ValueError(f"unknown op {kind!r}")
    _require_text(op, "id")
    # Delete names a whole element, so it needs no field.
    if kind != "delete":
        _require_text(op, "field")
    if kind in ("set", "add") and "value" not in op:
        raise KeyError("op requires 'value'")
    clock = op.get("clock")
    # A bool is an int in Python, but it is never a clock.
    if isinstance(clock, bool) or not isinstance(clock, int):
        raise ValueError("clock must be an int")
    _require_text(op, "actor")
    return op


# Require a non-empty string under the given key.
def _require_text(op: dict, key: str) -> None:
    value = op.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} must be a non-empty str")


# Turn the op's clock and actor into the meta entry that records the write.
def _stamp(op: dict) -> Dict[str, Any]:
    return {"clock": op["clock"], "actor": op["actor"]}


# Apply one mutation to a document and return the same op.
def apply(document: dict, op: dict) -> dict:
    """Apply one mutation to a document. Every write goes through here.

    The op shape:
        {"op": "set"|"add"|"remove"|"delete", "id": <id>, "field": <path>,
         "value": <val>, "actor": <str>, "clock": <int>}

    Returns the op unchanged so callers can log it.
    """
    if not isinstance(document, dict):
        raise TypeError("document must be a dict")
    _validated(op)

    kind = op["op"]
    element_id = op["id"]
    elements = document.setdefault("elements", {})
    if not isinstance(elements, dict):
        raise TypeError("document['elements'] must be a dict")

    # Delete drops the element and leaves a tombstone behind.
    if kind == "delete":
        elements.pop(element_id, None)
        tombstones = document.setdefault("_tombstones", [])
        if element_id not in tombstones:
            tombstones.append(element_id)
        document.setdefault("_meta", {})[f"{element_id}.*"] = _stamp(op)
        return op

    # A missing element record is created, so a write never depends on load order.
    record = elements.setdefault(element_id, {})
    field = op["field"]
    if kind == "set":
        _set_path(record, field, deepcopy(op["value"]))
    elif kind == "add":
        _add_member(record, field, deepcopy(op["value"]))
    else:
        _remove_member(record, field, op["value"])

    # Remember who wrote this exact field and when.
    document.setdefault("_meta", {})[f"{element_id}.{field}"] = _stamp(op)
    return op


# Walk to the dict that holds the last path part, creating missing dicts.
def _container(record: dict, parts: list[str]) -> dict:
    node = record
    for part in parts:
        child = node.get(part)
        if not isinstance(child, dict):
            child = {}
            node[part] = child
        node = child
    return node


# Write one value at a dot-path inside an element record.
def _set_path(record: dict, field: str, value: Any) -> None:
    parts = field.split(".")
    _container(record, parts[:-1])[parts[-1]] = value


# Append a value to the list at a dot-path, but only once.
def _add_member(record: dict, field: str, value: Any) -> None:
    parts = field.split(".")
    holder = _container(record, parts[:-1])
    members = holder.get(parts[-1])
    # A missing or non-list field starts as an empty list.
    if not isinstance(members, list):
        members = []
        holder[parts[-1]] = members
    if value not in members:
        members.append(value)


# Remove a value from the list at a dot-path, doing nothing when it is absent.
def _remove_member(record: dict, field: str, value: Any) -> None:
    parts = field.split(".")
    holder = record
    # Walk without creating anything: a missing path means nothing to remove.
    for part in parts[:-1]:
        holder = holder.get(part)
        if not isinstance(holder, dict):
            return
    members = holder.get(parts[-1])
    if isinstance(members, list) and value in members:
        members.remove(value)


# Merge two document snapshots without mutating either input.
def merge(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two document snapshots.

    Rules (from design section 12):
    - Last-writer-wins per field, ordered by (clock, actor).
    - Tombstones delete an element for good.
    - Lists union with duplicates removed.
    - Unknown fields and unknown ids survive untouched.
    """
    if not isinstance(a, dict) or not isinstance(b, dict):
        raise TypeError("merge inputs must be dicts")

    result = deepcopy(a)
    elements_a = a.get("elements") or {}
    elements_b = b.get("elements") or {}
    meta_a = a.get("_meta") or {}
    meta_b = b.get("_meta") or {}

    # A tombstone from either side removes the id from the merged world.
    tombstones = _union(a.get("_tombstones") or [], b.get("_tombstones") or [])
    result["_tombstones"] = tombstones

    merged_elements = {}
    for element_id in _union(list(elements_a), list(elements_b)):
        if element_id in tombstones:
            continue
        if element_id not in elements_a:
            merged_elements[element_id] = deepcopy(elements_b[element_id])
        elif element_id not in elements_b:
            merged_elements[element_id] = deepcopy(elements_a[element_id])
        else:
            merged_elements[element_id] = _merge_record(
                element_id, elements_a[element_id], elements_b[element_id], meta_a, meta_b
            )
    result["elements"] = merged_elements

    # The meta union keeps the winning stamp on every conflict.
    result["_meta"] = _merge_meta(meta_a, meta_b)

    # Unknown top-level keys survive; the three known keys were handled above.
    for key, b_value in b.items():
        if key in ("elements", "_meta", "_tombstones"):
            continue
        if key not in result:
            result[key] = deepcopy(b_value)
        else:
            result[key] = _merge_unknown(result[key], b_value)

    return result


# Merge one element record field by field, letting stamps decide each winner.
def _merge_record(
    path: str, a_rec: dict, b_rec: dict, meta_a: dict, meta_b: dict
) -> dict:
    result = deepcopy(a_rec)
    for key, b_value in b_rec.items():
        field = f"{path}.{key}"
        if key not in result:
            result[key] = deepcopy(b_value)
            continue
        a_value = result[key]
        # Lists always union, so a member added on either side is kept.
        if isinstance(a_value, list) and isinstance(b_value, list):
            result[key] = _union(a_value, b_value)
            continue
        entry_a = meta_a.get(field)
        entry_b = meta_b.get(field)
        # A stamp on this exact field decides the whole value.
        if entry_a is not None or entry_b is not None:
            if _a_wins(entry_a, entry_b):
                continue
            result[key] = deepcopy(b_value)
            continue
        # Unstamped dicts merge key by key; everything else goes to b.
        if isinstance(a_value, dict) and isinstance(b_value, dict):
            result[key] = _merge_record(field, a_value, b_value, meta_a, meta_b)
        else:
            result[key] = deepcopy(b_value)
    return result


# Decide whether side a beats side b for one field; b wins with no stamp.
def _a_wins(entry_a: Any, entry_b: Any) -> bool:
    if entry_a is None:
        return False
    if entry_b is None:
        return True
    return _stamp_tuple(entry_a) > _stamp_tuple(entry_b)


# Turn a meta entry into the pair we compare; missing parts sort lowest.
def _stamp_tuple(entry: dict) -> tuple:
    return (entry.get("clock", -1), entry.get("actor", ""))


# Union two meta maps, keeping the winning stamp when both name a field.
def _merge_meta(meta_a: dict, meta_b: dict) -> dict:
    result = deepcopy(meta_a)
    for field, entry in meta_b.items():
        if field not in result or _stamp_tuple(entry) >= _stamp_tuple(result[field]):
            result[field] = deepcopy(entry)
    return result


# Merge two values with b winning on conflict, recursing into dicts and lists.
def _merge_unknown(a_value: Any, b_value: Any) -> Any:
    if isinstance(a_value, dict) and isinstance(b_value, dict):
        result = deepcopy(a_value)
        for key, value in b_value.items():
            if key in result:
                result[key] = _merge_unknown(result[key], value)
            else:
                result[key] = deepcopy(value)
        return result
    if isinstance(a_value, list) and isinstance(b_value, list):
        return _union(a_value, b_value)
    return deepcopy(b_value)


# Union two lists in order, dropping duplicates and copying every item.
def _union(a_items: list, b_items: list) -> list:
    result = []
    for item in list(a_items) + list(b_items):
        if item not in result:
            result.append(deepcopy(item))
    return result
