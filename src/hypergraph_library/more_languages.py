# Says which nodes are pieces in C, C++, Java, Rust, bash and XML, and where the first line and the inside of a block are.

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from hypergraph_library.languages import Found, _child, _comment, _span, _text, short

# The nodes that hold the rows of a block between braces.
_BODIES = {
    "compound_statement", "field_declaration_list", "declaration_list", "enumerator_list", "block", "class_body", "constructor_body", "interface_body", "enum_body",
    "annotation_type_body", "switch_block", "match_block", "enum_variant_list",
}  # fmt: skip


# Say whether a node stands right behind the word "else".
def _behind_else(node: Any) -> bool:
    return node.prev_sibling is not None and node.prev_sibling.type == "else"


# Find the block that belongs to a node itself. The one behind "else" belongs to that.
def _body(node: Any) -> Any:
    return next((child for child in node.children if child.type in _BODIES and not _behind_else(child)), None)


# Say where the first line of a block stands and where its inside, in bytes.
def _places(first: int, body: Any) -> dict[str, tuple[int, int]]:
    if body is None or not body.child_count or body.children[0].type != "{":
        return {}
    closed = body.children[-1].type == "}"
    return {"head": (first, body.start_byte), "inside": (body.start_byte + 1, body.end_byte - closed)}


# Read the words of a node from one place to another.
def _between(node: Any, first: int, last: int) -> str:
    return node.text[max(0, first - node.start_byte) : last - node.start_byte].decode("utf-8", errors="replace")


# Name a node by its first line.
def _line(node: Any, body: Any) -> str:
    words = _between(node, node.start_byte, body.start_byte if body is not None else node.end_byte)
    return short(words.rstrip(" \t\r\n:;,{"))


# Describe a row that may have a block. "Inner" is the node with the block when another one is around it.
def _row(kind: str, node: Any, name: str = "", inner: Any = None, first: int | None = None, named: Any = None) -> Found:
    body = _body(inner if inner is not None else node)
    found = Found(kind, name or _line(node, body), _places(node.start_byte if first is None else first, body), inside=inner)
    if named is not None:
        found.spans["name"] = _span(named)
    return found


# Let a sign right behind a row belong to it.
def _with_sign(found: Found, node: Any, *signs: str) -> Found:
    behind = node.next_sibling
    if behind is not None and behind.type in signs:
        found.end = behind.end_byte
    return found


# Describe "else" with its block, or together with the "if" behind it.
def _else(node: Any, inner: Any, first: int) -> Found:
    if inner is not None and inner.type in ("if_statement", "if_expression"):
        return Found("branch", f"else {_line(inner, _body(inner))}", _places(first, _body(inner)), inside=inner)
    places = _places(first, inner) if inner is not None and inner.type in _BODIES else {}
    return Found("branch", "else", places, inside=inner)


# ---- C and C++ ----

_C_TYPES = {"struct_specifier", "union_specifier", "enum_specifier", "class_specifier"}
_C_CONDITIONS = {"preproc_if", "preproc_ifdef", "preproc_else", "preproc_elif", "preproc_elifdef"}


# Find the name in a declarator such as "*name[3]" or "name(int x)".
def _declared(node: Any) -> Any:
    while (inner := node.child_by_field_name("declarator") or (node.named_children[0] if node.type in ("reference_declarator", "parenthesized_declarator") and node.named_children else None)) is not None:
        node = inner
    return node


# Say whether a declarator is one of a function.
def _is_function(node: Any) -> bool:
    while node is not None and node.type != "function_declarator":
        node = node.child_by_field_name("declarator") or (node.named_children[0] if node.type == "reference_declarator" else None)
    # In "(*name)(int)" a variable is declared.
    return node is not None and (inner := node.child_by_field_name("declarator")) is not None and inner.type != "parenthesized_declarator"


# Describe a line such as "#ifdef X" with everything up to its end.
def _c_condition(node: Any) -> Found:
    asked = node.child_by_field_name("condition") or node.child_by_field_name("name")
    head = (asked if asked is not None else node.children[0]).end_byte
    behind = node.child_by_field_name("alternative") or _child(node, "#endif")
    kind = "statement" if node.type in ("preproc_if", "preproc_ifdef") else "branch"
    return Found(kind, short(_between(node, node.start_byte, head)), {"head": (node.start_byte, head), "inside": (head, behind.start_byte if behind is not None else node.end_byte)})


# Describe a declaration: of a type, a function, or variables.
def _c_declaration(node: Any) -> Found:
    what, names = node.child_by_field_name("type"), node.children_by_field_name("declarator")
    if what is not None and what.type in _C_TYPES and _body(what) is not None:
        named = _declared(names[0]) if names else what.child_by_field_name("name")
        return _row("class", node, _text(named) if named is not None else "", what, named=named)
    if not names:
        return _row("variable", node)
    named = _declared(names[0])
    if _is_function(names[0]):
        return Found("function", short(_text(named)), {"name": _span(named)})
    spans, value = {"name": _span(named)}, names[0].child_by_field_name("value") or node.child_by_field_name("default_value")
    if value is not None and len(names) == 1:
        spans["value"] = _span(value)
    return Found("variable", short(", ".join(_text(_declared(one)) for one in names)), spans)


# Find pieces of C and C++.
def _c(node: Any, around: str) -> Found | None:
    kind = node.type
    if kind == "comment":
        return _comment(node)
    if kind == "preproc_include":
        path = node.child_by_field_name("path")
        return Found("import", short(_text(path).strip('<>"')) if path is not None else _line(node, None))
    if kind in ("preproc_def", "preproc_function_def"):
        named = node.child_by_field_name("name")
        return Found("variable", _text(named), {"name": _span(named)})
    if kind in _C_CONDITIONS:
        return _c_condition(node)
    if kind == "preproc_call":
        return Found("statement", _line(node, None))
    if kind == "function_definition":
        declarator = node.child_by_field_name("declarator")
        named = _declared(declarator) if declarator is not None else None
        return _row("function", node, short(_text(named)) if named is not None else "", named=named)
    if kind == "template_declaration":
        # What the template is for stands in the last part.
        inner = next((child for child in reversed(node.named_children) if child.type != "comment"), None)
        found = _c(inner, "") if inner is not None else None
        if found is None or inner.type == "template_parameter_list":
            return Found("statement", _line(node, None))
        found.inside, found.end = found.inside or inner, None
        return _with_sign(found, node, ";") if inner.type in _C_TYPES else found
    if kind in _C_TYPES:
        # A type that is only used is no row.
        if _body(node) is None or around in ("declaration", "field_declaration", "type_definition"):
            return None
        named = node.child_by_field_name("name")
        return _with_sign(_row("class", node, short(_text(named)) if named is not None else "", named=named), node, ";")
    if kind in ("namespace_definition", "linkage_specification") and _body(node) is not None:
        named = node.child_by_field_name("name")
        return _row("class", node, short(_text(named)) if named is not None else "", named=named)
    if kind in ("declaration", "field_declaration", "type_definition"):
        # In the head of a loop or a condition it is no row of its own.
        return None if around.startswith("for_") or around in ("condition_clause", "init_statement") else _c_declaration(node)
    if kind == "enumerator":
        named, value = node.child_by_field_name("name"), node.child_by_field_name("value")
        return _with_sign(Found("variable", _text(named), {"name": _span(named), **({"value": _span(value)} if value is not None else {})}), node, ",")
    if kind == "access_specifier" and around == "field_declaration_list":
        return _with_sign(Found("statement", f"{_text(node)}:"), node, ":")
    if kind in ("using_declaration", "namespace_alias_definition"):
        return Found("import", _line(node, None).removeprefix("using "))
    if kind == "alias_declaration":
        named = node.child_by_field_name("name")
        return Found("variable", _text(named), {"name": _span(named)})
    if kind == "else_clause":
        return _else(node, next((child for child in node.named_children if child.type != "comment"), None), node.start_byte)
    if kind == "catch_clause":
        return _row("branch", node)
    if kind == "case_statement":
        colon = _child(node, ":")
        if colon is None:
            return Found("branch", _line(node, None))
        return Found("branch", short(_between(node, node.start_byte, colon.start_byte)), {"head": (node.start_byte, colon.start_byte), "inside": (colon.end_byte, node.end_byte)})
    if kind == "compound_statement":
        # Braces alone are a row only among other rows.
        return Found("statement", "{ }", {"inside": (node.start_byte + 1, node.end_byte - 1)}) if around == "compound_statement" else None
    if kind in ("friend_declaration", "static_assert_declaration", "template_instantiation") or (kind.endswith("_statement") or kind == "for_range_loop"):
        return _row("statement", node) if _text(node) != ";" else None
    return None


# ---- Java ----

_JAVA_TYPES = {"class_declaration", "interface_declaration", "enum_declaration", "record_declaration", "annotation_type_declaration"}
_JAVA_FUNCTIONS = {"method_declaration", "constructor_declaration", "compact_constructor_declaration", "annotation_type_element_declaration"}


# Say where a declaration begins behind its annotations.
def _behind_annotations(node: Any) -> int:
    marks = _child(node, "modifiers")
    if marks is None:
        return node.start_byte
    word = next((child for child in marks.children if not child.type.endswith("annotation") and not child.type.endswith("comment")), None)
    return word.start_byte if word is not None else marks.next_sibling.start_byte if marks.next_sibling is not None else node.start_byte


# Find pieces of Java.
def _java(node: Any, around: str) -> Found | None:
    kind = node.type
    if kind in ("line_comment", "block_comment"):
        return _comment(node)
    if kind in ("package_declaration", "import_declaration"):
        return Found("import", _line(node, None).removeprefix("package ").removeprefix("import "))
    if around == "if_statement" and _behind_else(node):
        found = _else(node, node, node.prev_sibling.start_byte)
        found.start = node.prev_sibling.start_byte
        return found
    if kind in _JAVA_TYPES or kind in _JAVA_FUNCTIONS:
        named = node.child_by_field_name("name")
        return _row("class" if kind in _JAVA_TYPES else "function", node, short(_text(named)) if named is not None else "", first=_behind_annotations(node), named=named)
    if kind in ("field_declaration", "local_variable_declaration", "constant_declaration"):
        parts = node.children_by_field_name("declarator")
        if around.startswith(("for_", "enhanced_for", "resource")) or not parts:
            return None
        named, value = parts[0].child_by_field_name("name"), parts[0].child_by_field_name("value")
        spans = {"name": _span(named), **({"value": _span(value)} if value is not None and len(parts) == 1 else {})}
        return Found("variable", short(", ".join(_text(one.child_by_field_name("name")) for one in parts)), spans)
    if kind == "enum_constant":
        named = node.child_by_field_name("name")
        return _with_sign(_row("variable", node, _text(named), named=named), node, ",")
    if kind in ("catch_clause", "finally_clause", "switch_rule"):
        return _row("branch", node)
    if kind == "switch_block_statement_group":
        colon = next((child for child in reversed(node.children) if child.type == ":"), None)
        if colon is None:
            return Found("branch", _line(node, None))
        return Found("branch", short(_between(node, node.start_byte, colon.start_byte)), {"head": (node.start_byte, colon.start_byte), "inside": (colon.end_byte, node.end_byte)})
    if (kind == "switch_expression" and around in _BODIES | {"switch_block_statement_group", "program"}) or kind == "static_initializer":
        return _row("statement", node)
    if kind == "explicit_constructor_invocation" or (kind.endswith("_statement") and _text(node) != ";"):
        return _row("statement", node)
    return None


# ---- Rust ----

_RUST_TYPES = {"struct_item", "enum_item", "union_item", "trait_item", "impl_item", "mod_item", "foreign_mod_item"}
_RUST_VALUES = {"const_item", "static_item", "type_item", "associated_type", "let_declaration"}
_RUST_BLOCKS = {"if_expression", "match_expression", "for_expression", "while_expression", "loop_expression", "unsafe_block", "async_block", "const_block"}


# Find pieces of Rust.
def _rust(node: Any, around: str) -> Found | None:
    kind = node.type
    if kind in ("line_comment", "block_comment"):
        return _comment(node)
    if kind in ("attribute_item", "inner_attribute_item"):
        # It speaks about what follows, as a comment does, and moves with it.
        return Found("comment", short(_text(node).lstrip("#!")))
    if kind in ("use_declaration", "extern_crate_declaration"):
        return Found("import", _line(node, None).removeprefix("pub ").removeprefix("use "))
    if kind in _RUST_TYPES:
        named = node.child_by_field_name("name")
        name = _line(node, _body(node)) if named is None else short(_text(named))
        return _row("class" if _body(node) is not None or kind != "mod_item" else "import", node, name, named=named)
    if kind in ("function_item", "function_signature_item", "macro_definition"):
        named = node.child_by_field_name("name")
        return _row("function", node, _text(named) if named is not None else "", named=named)
    if kind in _RUST_VALUES:
        named, value = node.child_by_field_name("name") or node.child_by_field_name("pattern"), node.child_by_field_name("value")
        spans = {"name": _span(named), **({"value": _span(value)} if value is not None else {})} if named is not None else {}
        return Found("variable", short(_text(named)) if named is not None else "", spans)
    if kind in ("field_declaration", "enum_variant"):
        named = node.child_by_field_name("name")
        return _with_sign(_row("variable", node, _text(named), named=named), node, ",")
    if kind == "else_clause":
        return _else(node, next((child for child in node.named_children if "comment" not in child.type), None), node.start_byte)
    if kind == "match_arm":
        value = node.child_by_field_name("value")
        if value is not None and value.type == "block" and _child(value, "{") is not None and value.children[0].type == "{":
            return _with_sign(Found("branch", short(_between(node, node.start_byte, value.start_byte)), _places(node.start_byte, value), inside=value), node, ",")
        return _with_sign(Found("branch", _line(node, None)), node, ",")
    if kind == "expression_statement":
        inner = node.named_children[0] if node.named_children else None
        if inner is None:
            return None
        return _row("statement", node, _line(inner, _body(inner)) if inner.type in _RUST_BLOCKS else _line(node, None), inner)
    if around in ("block", "source_file", "declaration_list") and node.is_named and kind not in ("empty_statement", "label", "ERROR", "shebang", "visibility_modifier"):
        # The last value of a block stands without a sign at its end.
        return _with_sign(_row("statement", node), node, ";")
    return None


# ---- bash ----

# Among the rows of these stand commands.
_SH_HOLDERS = {"program", "do_group", "compound_statement", "if_statement", "elif_clause", "else_clause", "case_item", "subshell"}
_SH_ROWS = {
    "command", "pipeline", "list", "redirected_statement", "test_command", "compound_statement", "subshell", "negated_command", "unset_command", "declaration_command",
    "if_statement", "while_statement", "for_statement", "c_style_for_statement", "case_statement",
}  # fmt: skip


_SH_BLOCKS = {"if_statement", "while_statement", "for_statement", "c_style_for_statement", "case_statement", "subshell", "compound_statement"}


# Say where a condition with its rows stands: up to the last word before "then", and behind it.
def _sh_condition(node: Any) -> dict[str, tuple[int, int]]:
    then = _child(node, "then")
    if then is None:
        return {}
    last = then.prev_named_sibling
    end = next((child for child in node.children if child.start_byte > then.start_byte and child.type in ("elif_clause", "else_clause", "fi")), None)
    return {"head": (node.start_byte, last.end_byte if last is not None else then.start_byte), "inside": (then.end_byte, end.start_byte if end is not None else node.end_byte)}


# Say where a loop with its rows stands.
def _sh_loop(node: Any) -> dict[str, tuple[int, int]]:
    group = _child(node, "do_group")
    if group is None:
        return _places(node.start_byte, _body(node))
    last, done = group.prev_named_sibling, _child(group, "done")
    # The brackets of a counting loop are no words of their own.
    before = group.prev_sibling
    while before is not None and before.type in (";", "\n"):
        before = before.prev_sibling
    end = max(last.end_byte if last is not None else 0, before.end_byte if before is not None else 0)
    return {"head": (node.start_byte, end), "inside": (group.children[0].end_byte, done.start_byte if done is not None else group.end_byte)}


# Say whether something is only asked: whether it stands in the condition of "if" or "while". No rows are there.
def _sh_asked(node: Any) -> bool:
    while (outer := node.parent) is not None:
        if outer.type == "while_statement" and node.type != "do_group":
            return True
        if outer.type in ("if_statement", "elif_clause") and (then := _child(outer, "then")) is not None and node.start_byte < then.start_byte:
            return True
        node = outer
    return False


# Find pieces of bash. The sign that ends a command goes along with it.
def _bash(node: Any, around: str) -> Found | None:
    found = _sh_piece(node, around)
    if found is not None and found.kind == "statement" and _sh_asked(node):
        return None
    return _with_sign(found, node, ";", "&") if found is not None and found.kind in ("statement", "variable", "function") else found


# Find a piece of bash without that sign.
def _sh_piece(node: Any, around: str) -> Found | None:
    kind = node.type
    if kind == "comment":
        return _comment(node)
    if around == "case_item" and kind == node.parent.children[0].type and node.id == node.parent.children[0].id:
        return None
    if around in ("if_statement", "elif_clause") and kind not in ("elif_clause", "else_clause"):
        then = _child(node.parent, "then")
        if then is None or node.start_byte < then.start_byte:
            return None
    if kind == "function_definition":
        named = node.child_by_field_name("name")
        return _row("function", node, _text(named) if named is not None else "", named=named)
    if around in _SH_HOLDERS and (kind == "variable_assignment" or (kind == "declaration_command" and node.named_child_count == 1 and node.named_children[0].type == "variable_assignment")):
        one = node if kind == "variable_assignment" else node.named_children[0]
        named, value = one.child_by_field_name("name"), one.child_by_field_name("value")
        return Found("variable", _text(named), {"name": _span(named), **({"value": _span(value)} if value is not None else {})})
    if kind == "elif_clause":
        places = _sh_condition(node)
        return Found("branch", short(_between(node, node.start_byte, places["head"][1])) if places else "elif", places)
    if kind == "else_clause":
        word = node.children[0]
        return Found("branch", "else", {"head": _span(word), "inside": (word.end_byte, node.end_byte)})
    if kind == "case_item":
        sign, end = _child(node, ")"), _child(node, ";;", ";&", ";;&")
        if sign is None:
            return Found("branch", _line(node, None))
        return Found("branch", short(_between(node, node.start_byte, sign.end_byte)), {"head": (node.start_byte, sign.end_byte), "inside": (sign.end_byte, end.start_byte if end is not None else node.end_byte)})
    # A block is a row wherever it stands, also behind a pipe. The braces of a function or a loop are no block of their own.
    block = kind in _SH_BLOCKS and not (kind == "compound_statement" and around in ("function_definition", "c_style_for_statement"))
    if kind not in _SH_ROWS or (around not in _SH_HOLDERS and not block):
        return None
    if kind in ("subshell", "compound_statement"):
        return Found("statement", _line(node, None), {"inside": (node.start_byte + 1, node.end_byte - 1)})
    if kind == "if_statement":
        places = _sh_condition(node)
    elif kind in ("while_statement", "for_statement", "c_style_for_statement"):
        places = _sh_loop(node)
    elif kind == "case_statement":
        word, end = _child(node, "in"), _child(node, "esac")
        places = {"head": (node.start_byte, word.prev_named_sibling.end_byte), "inside": (word.end_byte, end.start_byte)} if word is not None and end is not None else {}
    else:
        places = {}
    return Found("statement", short(_between(node, node.start_byte, places["head"][1] if places else node.end_byte)), places)


# ---- XML ----


# Find pieces of XML.
def _xml(node: Any, _around: str) -> Found | None:
    kind = node.type
    if kind == "Comment":
        return _comment(node)
    if kind in ("XMLDecl", "doctypedecl", "PI", "StyleSheetPI", "XmlModelPI"):
        return Found("doctype", short(_text(node).strip("<>?!")))
    if kind in ("CharData", "CDSect", "EntityRef", "CharRef"):
        return Found("text", short(_text(node))) if _text(node).strip() else None
    if kind == "Attribute":
        name, value = _child(node, "Name"), _child(node, "AttValue")
        # The quotes do not belong to the value.
        return Found("attribute", _text(name), {"name": _span(name), **({"value": (value.start_byte + 1, value.end_byte - 1)} if value is not None else {})})
    if kind != "element":
        return None
    tag, end = _child(node, "STag", "EmptyElemTag"), _child(node, "ETag")
    name = _child(tag, "Name") if tag is not None else None
    if name is None:
        return None
    spans = {"name": _span(name)}
    if tag.type == "STag":
        spans["inside"] = (tag.end_byte, end.start_byte if end is not None else node.end_byte)
    marks = [_text(one).partition("=")[2].strip("\"' ") for one in tag.children if one.type == "Attribute" and _text(one).startswith("id=")]
    return Found("element", short(_text(name) + "".join(f"#{one}" for one in marks)), spans)


MORE_RULES: dict[str, Callable[[Any, str], Found | None]] = {"c": _c, "cpp": _c, "java": _java, "rust": _rust, "bash": _bash, "xml": _xml}
