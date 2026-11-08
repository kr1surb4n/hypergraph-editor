# Node kind → color mappings.

# All values are non-bright (each RGBA channel ≤ 200) so the UI stays
# subdued and never competes with text or accent colors.  The map is the
# single source of truth for node colours; every representation (window,
# tab, inline child) reads from it.

NODE_COLORS: dict[str, tuple[list[int], list[int]]] = {
    # folder / box — the open-box green that already exists in the codebase.
    "folder": ([60, 80, 60, 255], [100, 150, 100, 255]),
    "box":    ([60, 80, 60, 255], [100, 150, 100, 255]),
    "open-box": ([60, 80, 60, 255], [100, 150, 100, 255]),

    # default — transparent background, used for plain nodes where the
    # renderer lets DPG use its default colours.  The background/outline
    # are set to transparent so the attribute dot remains hidden and no
    # extra background is drawn.
    "default": ([0, 0, 0, 0], [0, 0, 0, 0]),

    # file — bright red, high-contrast.
    "file": ([200, 50, 50, 255], [220, 70, 70, 255]),

    # note — bright yellow, high-contrast.
    "note": ([200, 180, 50, 255], [220, 190, 70, 255]),

    # group — a darker blue‑gray for group boxes.
    "group": ([50, 60, 70, 255], [90, 100, 120, 255]),

    # virtual / placeholder — a whiter gray so users can tell these are
    # generated / bridge elements rather than real files/folders.
    "virtual": ([180, 180, 190, 255], [200, 200, 210, 255]),
}