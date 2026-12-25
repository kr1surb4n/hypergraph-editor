"""Build DPG node themes from the :mod:`~editor.colors` dictionary.

The function :func:`apply_node_theme` is safe to call many times: it builds one
theme per kind on first use and binds it to the node, so later calls reuse the
same theme instead of failing on an already-existing DPG theme.
"""

import dearpygui.dearpygui as dpg

from .colors import NODE_COLORS

# Every kind-specific node theme lives under this prefix.
THEME_PREFIX = "theme-node-"


def _theme_tag(kind: str) -> str:
    # One shared theme per kind, so every node of one kind looks alike.
    return f"{THEME_PREFIX}{kind}"


def apply_node_theme(kind: str, tag: str) -> None:
    """Apply a kind-specific theme to a DPG node *tag*.

    The theme background and outline colours are looked up in
    :data:`~editor.colors.NODE_COLORS` by *kind*.  If *kind* is not in the
    dictionary the default (folder) colours are used.

    The theme is built once per kind and the node is bound to it, so re-applying
    is safe and a node re-created on redraw simply gets re-bound.
    """
    theme_tag = _theme_tag(kind)
    # DPG refuses a second theme with the same tag, so build it only once per kind.
    if not dpg.does_item_exist(theme_tag):
        with dpg.theme(tag=theme_tag):
            with dpg.theme_component(dpg.mvNode):
                bg, outline = NODE_COLORS.get(kind, NODE_COLORS["folder"])
                # Background colour.
                dpg.add_theme_color(
                    dpg.mvNodeCol_NodeBackground, bg, category=dpg.mvThemeCat_Nodes,
                )
                # Hover colour — add a small per-channel boost, clamp at 255.
                hover = [min(c + 20, 255) for c in bg]
                dpg.add_theme_color(
                    dpg.mvNodeCol_NodeBackgroundHovered, hover,
                    category=dpg.mvThemeCat_Nodes,
                )
                # Selected colour — bigger boost.
                selected = [min(c + 40, 255) for c in bg]
                dpg.add_theme_color(
                    dpg.mvNodeCol_NodeBackgroundSelected, selected,
                    category=dpg.mvThemeCat_Nodes,
                )
                # Outline colour.
                dpg.add_theme_color(
                    dpg.mvNodeCol_NodeOutline, outline,
                    category=dpg.mvThemeCat_Nodes,
                )
                # General node styles.
                dpg.add_theme_style(
                    dpg.mvNodeStyleVar_NodePadding, 6, 6,
                    category=dpg.mvThemeCat_Nodes,
                )
                dpg.add_theme_style(
                    dpg.mvNodeStyleVar_NodeCornerRounding, 4,
                    category=dpg.mvThemeCat_Nodes,
                )
            # Node-attribute (the little "dot") — hide it by making it transparent.
            with dpg.theme_component(dpg.mvNodeAttribute):
                dpg.add_theme_color(
                    dpg.mvNodeCol_NodeBackground, [0, 0, 0, 0],
                    category=dpg.mvThemeCat_Nodes,
                )
                dpg.add_theme_color(
                    dpg.mvNodeCol_NodeOutline, [0, 0, 0, 0],
                    category=dpg.mvThemeCat_Nodes,
                )
                dpg.add_theme_style(
                    dpg.mvNodeStyleVar_PinCircleRadius, 0,
                    category=dpg.mvThemeCat_Nodes,
                )
    # Bind every call: a node item re-created on redraw starts unbound again.
    dpg.bind_item_theme(tag, theme_tag)
