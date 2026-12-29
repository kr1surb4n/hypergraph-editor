# Says which nodes of a parsed file are pieces, for each language: what kind, what name, and where name and value are.

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# A longer name is cut.
LONGEST_NAME = 60

# The languages by the ends of file names.
SUFFIXES = {
    ".html": "html", ".htm": "html", ".css": "css", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "javascript",
    ".py": "python", ".pyw": "python", ".pyi": "python", ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".md": "markdown", ".markdown": "markdown", ".txt": "text",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp", ".hxx": "cpp", ".java": "java", ".rs": "rust", ".sh": "bash", ".bash": "bash",
    ".xml": "xml", ".xsd": "xml", ".xsl": "xml", ".xslt": "xml", ".svg": "xml", ".rss": "xml", ".atom": "xml", ".ui": "xml",
}
# In these languages rows are elements between tags.
TAGS = ("html", "xml")
# A file with a name that is read under this one when only its language is known.
NAMES = {"python": "a.py", "javascript": "a.js", "css": "a.css", "c": "a.c", "cpp": "a.cpp", "java": "a.java", "rust": "a.rs", "bash": "a.sh"}  # fmt: skip


@dataclass
class Found:
    # What a node is. The places are counted in bytes.
    kind: str
    name: str
    spans: dict[str, tuple[int, int]] = field(default_factory=dict)
    # Look for more pieces inside this node instead of the found one.
    inside: Any = None
    # The language of the words in this node, when it is another one.
    embedded: tuple[Any, str] | None = None
    # The part of the node that is the piece, when the rest only stands behind it.
    only: Any = None
    # Where the piece ends, when a sign behind the node belongs to it.
    end: int | None = None
    # Where the piece begins, when a word before the node belongs to it.
    start: int | None = None


# The nodes that hold the rows of a block.
_BLOCKS = {"block", "statement_block", "class_body", "switch_body", "keyframe_block_list"}


# Say where the first line of a block of code stands, and where its inside, both counted in bytes. No block has none.
def block_places(node: Any, found: Found) -> dict[str, tuple[int, int]]:
    inner = found.inside if found.inside is not None else node
    value = inner.child_by_field_name("value") if inner.type == "variable_declarator" else None
    if inner.type in ("lexical_declaration", "variable_declaration"):
        parts = [child for child in inner.children if child.type == "variable_declarator"]
        value = parts[0].child_by_field_name("value") if len(parts) == 1 else None
    holder = value if value is not None and value.type in _JS_VALUES else inner
    block = next((child for child in holder.children if child.type in _BLOCKS), None)
    colon = next((child for child in holder.children if child.type == ":"), None)
    if block is not None and block.child_count and block.children[0].type == "{":
        closed = block.children[-1].type == "}"
        return {"head": (node.start_byte, block.start_byte), "inside": (block.start_byte + 1, block.end_byte - closed)}
    if colon is not None and (block is not None or inner.type.startswith("switch_")):
        end = block.end_byte if block is not None else node.end_byte
        return {"head": (inner.start_byte, colon.start_byte), "inside": (colon.end_byte, end)}
    return {}


# Bring words into one short line.
def short(text: str) -> str:
    # What is far behind cannot be part of a short name.
    name = " ".join(text[:2000].split())
    return name if len(name) <= LONGEST_NAME else f"{name[: LONGEST_NAME - 1].rstrip()}…"


# Read the words of a node.
def _text(node: Any) -> str:
    return node.text.decode("utf-8", errors="replace")


# Give the place of a node.
def _span(node: Any) -> tuple[int, int]:
    return (node.start_byte, node.end_byte)


# Find the first child of one of these types, or None.
def _child(node: Any, *types: str) -> Any:
    return next((child for child in node.children if child.type in types), None)


# Name a comment by its words.
def _comment(node: Any) -> Found:
    return Found("comment", short(_text(node).strip(" \t\r\n#/*<!->")))


# Name a node by what stands before its block.
def _head(node: Any, *ends: str) -> str:
    block = _child(node, *ends)
    words = node.text[: block.start_byte - node.start_byte] if block is not None else node.text
    return short(words.decode("utf-8", errors="replace").rstrip(" \t\r\n:;{"))


# ---- HTML ----


# Read a tag's name, id and classes as in CSS.
def _element_name(tag: Any) -> str:
    name = _child(tag, "tag_name")
    words = _text(name) if name is not None else ""
    marks = {"id": "", "class": ""}
    for attribute in tag.children:
        if attribute.type == "attribute":
            found = _html(attribute, "")
            if found.name in marks and "value" in found.spans:
                start, end = (place - attribute.start_byte for place in found.spans["value"])
                marks[found.name] = attribute.text[start:end].decode("utf-8", errors="replace")
    return short(words + "".join(f"#{one}" for one in marks["id"].split()) + "".join(f".{one}" for one in marks["class"].split()))


# Say which language a script has: only JavaScript is read further.
def _is_javascript(tag: Any) -> bool:
    for attribute in tag.children:
        if attribute.type == "attribute" and _text(attribute).lower().startswith("type"):
            return any(word in _text(attribute).lower() for word in ("javascript", "module", "babel"))
    return True


# These elements hold nothing.
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


# Find pieces of HTML.
def _html(node: Any, around: str) -> Found | None:
    kind = node.type
    if kind == "start_tag" and around == "ERROR":
        # Where the end of an element is not known, its first tag stands for it.
        name = _child(node, "tag_name")
        return Found("element", _element_name(node), {"name": _span(name)} if name is not None else {})
    if kind == "comment":
        return _comment(node)
    if kind == "doctype":
        return Found("doctype", short(_text(node)[2:-1].partition(" ")[2]))
    if kind in ("text", "entity"):
        return Found("text", short(_text(node)))
    if kind == "attribute":
        name, value = _child(node, "attribute_name"), _child(node, "attribute_value", "quoted_attribute_value")
        spans = {"name": _span(name)} if name is not None else {}
        if value is not None:
            # The quotes do not belong to the value.
            spans["value"] = _span(value) if value.type == "attribute_value" else (value.start_byte + 1, value.end_byte - 1)
        return Found("attribute", _text(name) if name is not None else "", spans)
    if kind not in ("element", "script_element", "style_element"):
        return None
    tag, end, words = _child(node, "start_tag", "self_closing_tag"), _child(node, "end_tag"), _child(node, "raw_text")
    if tag is None:
        return None
    name = _child(tag, "tag_name")
    spans = {"name": _span(name)} if name is not None else {}
    if name is not None and _text(name).lower() in VOID:
        return Found("element", _element_name(tag), spans, only=tag)
    if tag.type == "start_tag":
        spans["inside"] = (tag.end_byte, end.start_byte if end is not None else node.end_byte)
    language = "css" if kind == "style_element" else "javascript" if kind == "script_element" and _is_javascript(tag) else None
    return Found("element", _element_name(tag), spans, embedded=(words, language) if words is not None and language else None)


# ---- CSS ----


# Find pieces of CSS.
def _css(node: Any, _around: str) -> Found | None:
    kind = node.type
    if kind in ("comment", "js_comment"):
        return _comment(node)
    if kind in ("rule_set", "keyframe_block"):
        return Found("rule", _head(node, "block"), {"name": _span(node.children[0])})
    if kind == "declaration":
        name, colon = node.children[0], _child(node, ":")
        # The sign at the end does not belong to the value.
        parts = [child for child in node.children if colon is not None and child.start_byte >= colon.end_byte and child.type != ";"]
        spans = {"name": _span(name), **({"value": (parts[0].start_byte, parts[-1].end_byte)} if parts else {})}
        return Found("declaration", _text(name), spans)
    if kind == "at_rule" or (kind.endswith("_statement") and kind != "postcss_statement"):
        return Found("at-rule", _head(node, "block", "keyframe_block_list"))
    return None


# ---- JavaScript ----

_JS_FUNCTIONS = {"function_declaration", "generator_function_declaration", "method_definition"}
_JS_VALUES = {"arrow_function", "function_expression", "generator_function"}
_JS_BRANCHES = {"else_clause", "catch_clause", "finally_clause", "switch_case", "switch_default"}


# Find pieces of JavaScript.
def _javascript(node: Any, around: str) -> Found | None:
    kind = node.type
    if kind in ("comment", "html_comment"):
        return _comment(node)
    if kind == "import_statement":
        source = node.child_by_field_name("source")
        return Found("import", short(_text(source).strip("'\"`")) if source is not None else _head(node))
    if kind == "export_statement":
        inner = node.child_by_field_name("declaration")
        found = _javascript(inner, kind) if inner is not None else None
        if found is None:
            return Found("export", _head(node))
        found.inside = inner
        return found
    if kind in _JS_FUNCTIONS or kind == "class_declaration":
        return _named(node, "class" if kind == "class_declaration" else "function", "name")
    if kind == "field_definition":
        found, behind = _named(node, "variable", "property", "value"), node.next_sibling
        found.end = behind.end_byte if behind is not None and behind.type == ";" else None
        return found
    if kind in ("lexical_declaration", "variable_declaration"):
        # In the head of a loop it is no statement of its own.
        if around.startswith("for_"):
            return None
        parts = [child for child in node.children if child.type == "variable_declarator"]
        if len(parts) != 1:
            return Found("variable", short(", ".join(_text(part.child_by_field_name("name") or part) for part in parts)))
        found, value = _named(parts[0], "variable", "name", "value"), parts[0].child_by_field_name("value")
        found.kind = "function" if value is not None and value.type in _JS_VALUES else "variable"
        return found
    if kind == "else_clause" and _child(node, "if_statement") is not None:
        # "else if" is one branch, and its own "else" lies in it.
        inner = _child(node, "if_statement")
        return Found("branch", f"else {_head(inner, 'statement_block', 'else_clause')}", inside=inner)
    if kind in _JS_BRANCHES:
        return Found("branch", _head(node, "statement_block", "if_statement", *((":",) if kind.startswith("switch") else ())) or "else")
    if kind.endswith("_statement") and kind != "empty_statement":
        return Found("statement", _head(node, "statement_block", "switch_body", "else_clause"))
    return None


# Describe a node by its fields: the name, and the value when there is one.
def _named(node: Any, kind: str, name: str, value: str | None = None) -> Found:
    fields = {"name": node.child_by_field_name(name), "value": node.child_by_field_name(value) if value else None}
    spans = {key: _span(one) for key, one in fields.items() if one is not None}
    return Found(kind, short(_text(fields["name"])) if fields["name"] is not None else "", spans)


# ---- Python ----

_PY_BRANCHES = {"elif_clause", "else_clause", "except_clause", "except_group_clause", "finally_clause", "case_clause"}
_PY_IMPORTS = {"import_statement", "import_from_statement", "future_import_statement"}


# Find pieces of Python.
def _python(node: Any, _around: str) -> Found | None:
    kind = node.type
    if kind == "comment":
        return _comment(node)
    if kind in ("class_definition", "function_definition"):
        return _named(node, "class" if kind == "class_definition" else "function", "name")
    if kind == "decorated_definition":
        # The decorators belong to what they stand above.
        inner = node.child_by_field_name("definition")
        found = _python(inner, kind) if inner is not None else None
        if found is not None:
            found.inside = inner
        return found
    if kind in _PY_IMPORTS:
        source = node.child_by_field_name("module_name")
        return Found("import", short(_text(source)) if source is not None else _head(node).removeprefix("import "))
    if kind in _PY_BRANCHES:
        return Found("branch", _head(node, "block"))
    if kind == "expression_statement" and node.named_child_count == 1:
        only = node.named_children[0]
        if only.type == "assignment":
            return _named(only, "variable", "left", "right")
        words = _child(only, "string_content") if only.type == "string" else None
        if words is not None:
            return Found("text", short(_text(words).strip().split("\n")[0]), {"value": _span(words)})
    if kind.endswith("_statement"):
        return Found("statement", _head(node, "block"))
    return None


# ---- data ----


# Say whether a node holds pairs or items.
def _holds_more(node: Any) -> bool:
    return node.type in ("block_mapping", "flow_mapping", "block_sequence", "flow_sequence", "object", "array")


# Name an item by its words when it holds only one value.
def _item_name(node: Any) -> str:
    # Go through the nodes that only wrap one other.
    while node.named_child_count == 1 and node.type != "string" and not _holds_more(node):
        node = node.named_children[0]
    return "" if _holds_more(node) or node.type == "block_node" else short(_text(node).strip("'\""))


# Describe a pair of a key and a value.
def _pair(node: Any) -> Found:
    found = _named(node, "pair", "key", "value")
    found.name = found.name.strip("'\"")
    return found


# Find pieces of JSON.
def _json(node: Any, around: str) -> Found | None:
    if node.type == "comment":
        return _comment(node)
    if node.type == "pair":
        return _pair(node)
    return Found("item", _item_name(node), {"value": _span(node)}) if around == "array" and node.is_named and node.type != "ERROR" else None


# Find pieces of YAML.
def _yaml(node: Any, around: str) -> Found | None:
    if node.type == "comment":
        return _comment(node)
    if node.type in ("block_mapping_pair", "flow_pair"):
        return _pair(node)
    if node.type == "block_sequence_item":
        value = next((child for child in node.named_children if child.type != "comment"), None)
        return Found("item", _item_name(value) if value is not None else "", {"value": _span(value)} if value is not None else {})
    return Found("item", _item_name(node), {"value": _span(node)}) if around == "flow_sequence" and node.type == "flow_node" else None


# What finds pieces in each language that has a grammar. It is given a node and the type of the node around it.
RULES: dict[str, Callable[[Any, str], Found | None]] = {
    "html": _html, "css": _css, "javascript": _javascript, "python": _python, "json": _json, "yaml": _yaml,
}  # fmt: skip
