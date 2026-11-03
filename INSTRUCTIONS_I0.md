# Instructions for fixing Add Box alias mapping (I0)

## Goal
Fix the "Add Box" button so it works when two nodes are selected. The button should create a new group box containing the selected nodes.

## Root Cause
`dpg.get_selected_nodes()` returns internal integer IDs (e.g., 32, 37), but node tags are strings (e.g., "node-8a87e100-9bd4-5373-b028-4d0afc768e07"). The lookup `node_to_element[tag]` fails because integer IDs are not in the map.

## Fix Plan
1. Modify `_on_add_box()` to resolve each selected internal ID to its string tag using `dpg.get_item_alias(item)`.
2. Add a test that confirms the current failure (empty list) and passes after the fix.
3. Implement the fix in small steps, verifying after each change.

## Steps

1. **Create a failing test** that confirms the current behavior (empty `ids` list) when two nodes are selected.
2. **Implement the alias mapping** inside `_on_add_box()` to resolve IDs → tags.
3. **Verify** the test passes and the manual "Add Box" flow works.
4. **Commit** with a clear message referencing the issue (I0).

## Test Structure (pytest)
- Use the existing `test_actions.py` file.
- Add a new test function with a descriptive name.
- Use fixtures from the existing test suite (Canvas, load).
- Assert that `ids` is empty before the fix and contains element IDs after the fix.

## Code Changes
- Edit `/home/kris/00___Castle/07__WorkShops/hypergraph/editor/actions.py` in the `_on_add_box()` function.
- Add `dpg.get_item_alias()` usage to resolve IDs.
- Ensure the test passes before and after the fix.

## Commit Message Template
```
chore(actions): fix Add Box selection alias mapping (I0)
- resolve internal node IDs to string tags via dpg.get_item_alias()
- add test for empty ids list when two nodes selected
```