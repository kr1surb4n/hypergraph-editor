# Open in new window — 2026-12-28

**Asked:** step 17 for folders and portals.

- Each window is a program of its own (`windows.py`), so closing or crashing one leaves the others alone. A window that ends with an error is reported in the one that opened it.
- Changes are saved before the new window opens. The folder that is already shown in this window is refused, because two windows on one canvas do not share changes before step 15.
- Every window title now names its folder and perspective.
