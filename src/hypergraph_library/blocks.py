# Puts rows into code: Python, JavaScript and CSS, in files of their own or inside a page.
# Knows where a row may stand, how far it is moved in, and how many empty lines belong between functions.

from __future__ import annotations

import re

from hypergraph_library.choosing import content, indent_of, moved_in
from hypergraph_library.languages import TAGS
from hypergraph_library.pieces import Piece, Pieces

CODE = ("python", "javascript", "css", "c", "cpp", "java", "rust", "bash")
# These languages open and close their blocks with braces and end their rows with a sign.
_BRACED = ("c", "cpp", "java", "rust")

# With these words a branch begins, and with those a block.
_BRANCHES = {
    "python": re.compile(r"(elif|else|except|finally|case)\b"),
    "javascript": re.compile(r"(else|catch|finally|case|default)\b"),
    "c": re.compile(r"(else|case|default)\b"),
    "cpp": re.compile(r"(else|catch|case|default)\b"),
    "java": re.compile(r"(else|catch|finally|case|default)\b"),
    "rust": re.compile(r"else\b"),
    "bash": re.compile(r"(elif|else)\b"),
}
_BLOCKS = {
    "python": re.compile(r"(async\s+)?(def|class|if|for|while|with|try|match|elif|else|except|finally|case)\b"),
    "javascript": re.compile(r"(export\s+(default\s+)?)?(async\s+)?(function|class|if|for|while|switch|try|do|else|catch|finally)\b"),
    "c": re.compile(r"(if|for|while|switch|do|else)\b|((static|extern|typedef)\s+)*(struct|union|enum)(\s+\w+)?$"),
    "cpp": re.compile(r"(if|for|while|switch|do|try|else|catch)\b|(template\s*<.*>\s*)?(class|struct|union|enum|namespace)\b[^=;()]*$"),
    "java": re.compile(r"(if|for|while|switch|do|try|else|catch|finally|synchronized)\b|([\w@]+\s+)*(class|interface|enum|record)\s+\w"),
    "rust": re.compile(r"(if|for|while|loop|match|unsafe|else)\b|(pub(\([^)]*\))?\s+)?((async|unsafe|const|extern(\s+\"\w+\")?)\s+)*(fn|struct|enum|trait|impl|mod|union)\b"),
}
_ACCESS = re.compile(r"(public|private|protected)\s*:$")
# The first line of a function: a type, a name and brackets.
_FUNCTION_HEAD = re.compile(r"[\w:<>*&~\[\],\s.@?]+\([^;{}=]*\)[\w\s&<>,:]*$")
# These at-rules of CSS are one line.
_SHORT_RULES = re.compile(r"@(import|charset|namespace)\b")

# Empty lines are kept around these.
_DEFINITIONS = ("function", "class", "rule", "at-rule")


class NoPlace(ValueError):
    # Says why a row cannot stand somewhere.
    pass


# ---- languages ----


# Give the language of the styles and scripts that an element of a page holds, or nothing.
def _inside_language(found: Pieces, piece: Piece) -> str:
    first, last = piece.spans.get("name", (0, 0))
    name = found.text[first:last].lower() if found.language == "html" and piece.kind == "element" else ""
    return {"style": "css", "script": "javascript"}.get(name, "")


# Say in which language a row is written.
def language_of_row(found: Pieces, piece: Piece) -> str:
    return next((language for one in piece.around() if (language := _inside_language(found, one))), found.language)


# Say in which language the rows inside a piece are written. No piece means the file.
def language_in(found: Pieces, outer: Piece | None) -> str:
    return found.language if outer is None else _inside_language(found, outer) or language_of_row(found, outer)


# ---- rows that belong together ----


# Find the comment that stands behind a row in the same line.
def remark_of(found: Pieces, piece: Piece) -> Piece | None:
    beside = piece.parent.children if piece.parent is not None else found.roots
    behind = next((one for one in beside if one.start >= piece.end), None)
    if language_of_row(found, piece) in TAGS or behind is None or behind.kind != "comment" or "\n" in found.text[piece.end : behind.start]:
        return None
    return behind


# List the comments right above a row of code, without an empty line between them.
def comments_above(found: Pieces, piece: Piece) -> list[Piece]:
    if language_of_row(found, piece) not in CODE or piece.kind in ("comment", "branch"):
        return []
    beside = content(piece.parent) if piece.parent is not None else found.roots
    place, above = next(number for number, one in enumerate(beside) if one is piece), []
    while place > 0 and beside[place - 1].kind == "comment" and found.text[beside[place - 1].end : beside[place].start].count("\n") == 1:
        place -= 1
        begin = found.text.rfind("\n", 0, beside[place].start) + 1
        # A comment behind another row speaks about that one.
        if found.text[begin : beside[place].start].strip():
            break
        above.append(beside[place])
    return above[::-1]


# ---- typed rows ----


# Say what a piece of code can hold, or why it holds nothing.
def check_holds(found: Pieces, outer: Piece | None) -> None:
    if outer is None or (_inside_language(found, outer) and "inside" in outer.spans):
        first, last = outer.spans["inside"] if outer is not None else (0, 0)
        if outer is not None and found.text[first:last].strip() and not content(outer):
            raise NoPlace("Scripts of this kind have no rows")
        return
    if "inside" not in outer.spans:
        raise NoPlace(f"“{outer.name}” holds no rows")


# Say whether the rows directly in a piece are branches only, as in "match" and "switch".
def _only_branches(found: Pieces, outer: Piece | None) -> bool:
    return outer is not None and outer.kind == "statement" and re.match(r"(match|switch|case)\b", found.text[outer.start : outer.start + 9]) is not None


# Say whether the rows directly in a piece end with commas: values of an enum, fields in Rust, arms of "match".
def _with_commas(found: Pieces, outer: Piece | None) -> bool:
    if outer is None or "head" not in outer.spans:
        return False
    language, head = language_in(found, outer), found.text[slice(*outer.spans["head"])]
    if language == "rust":
        return (outer.kind == "class" and re.search(r"\b(enum|struct|union)\b", head) is not None) or _only_branches(found, outer)
    return language in _BRACED and outer.kind == "class" and re.search(r"\benum\b", head) is not None


# Say whether functions and types are declared directly in a piece, and not commands given.
def _declares(found: Pieces, outer: Piece | None) -> bool:
    return outer is None or outer.kind == "class" or found.text.startswith("#if", outer.start)


# Complete typed words of C, C++, Java or Rust.
def _typed_braced(found: Pieces, outer: Piece | None, words: str, language: str) -> tuple[bool, str]:
    if words.startswith("#"):
        return False, words
    if language == "rust" and _only_branches(found, outer):
        return True, words + " {\n}" if words.endswith("=>") else words if words.endswith(("}", ",")) else words + ","
    branch = _BRANCHES[language].match(words) is not None
    if re.match(r"(case|default)\b", words) and language != "rust":
        return True, words if ":" in words or "->" in words else words + ":"
    if words.endswith((";", "}", ",")) or (language == "cpp" and _ACCESS.match(words)):
        return branch, words
    # In an enum of Java functions may follow the values.
    if _with_commas(found, outer) and (language != "java" or re.match(r"\w+\s*(\(.*\))?$", words)):
        return False, words + ","
    # A word before the name tells the head of a function from a call.
    function = language != "rust" and _declares(found, outer) and _FUNCTION_HEAD.match(words) and (re.match(r"[^(]*\w[\s*&]+[\w:~]+\s*\(", words) or (outer is not None and outer.kind == "class"))
    if not (_BLOCKS[language].match(words) or function or words.endswith("{")):
        return branch, words + ";"
    whole = words.rstrip("{ ") + " {\n}"
    if re.match(r"do\b", words):
        return branch, whole + " while (0);" if language != "java" else whole + " while (false);"
    if re.match(r"try\b", words):
        return branch, whole + (" catch (...) {\n}" if language == "cpp" else " catch (Exception error) {\n}")
    is_type = language in ("c", "cpp") and not function and re.match(r"(template\s*<.*>\s*|static\s+|extern\s+)*(class|struct|union|enum)\b", words)
    return branch, whole + ";" * bool(is_type)


# Complete typed words of bash.
def _typed_bash(found: Pieces, outer: Piece | None, words: str) -> tuple[bool, str]:
    if _only_branches(found, outer):
        words = words if ")" in words else words + ")"
        return True, words if words.endswith(";;") else words + ("\n  ;;" if words.endswith(")") else " ;;")
    head = typed_head("bash", words)
    if re.match(r"else\b", words):
        return True, "else\n  :"
    if words.startswith("elif "):
        return True, words if words != head and "\n" in words else f"{head}; then\n  :"
    # What is closed already is whole.
    if re.search(r"(\b(fi|done|esac)|\})$", words):
        return False, words
    if words.startswith("if "):
        return False, f"{head}; then\n  :\nfi"
    if re.match(r"(for|while|until|select)\s", words):
        return False, f"{head}; do\n  :\ndone"
    if words.startswith("case "):
        return False, f"{head} in\nesac"
    if re.match(r"(function\s+[\w:-]+(\s*\(\))?|[\w:-]+\s*\(\))$", head):
        return False, head + " {\n  :\n}"
    return False, words

# Complete typed words, so that they are a whole row. Say whether they are a branch.
def typed_code(found: Pieces, outer: Piece | None, words: str) -> tuple[bool, str]:
    language = language_in(found, outer)
    if words.startswith(("#", "//", "/*")) and not (language == "css" and words.startswith("#")) and not (language == "bash" and not words.startswith("#")):
        return False, words + " */" if words.startswith("/*") and not words.endswith("*/") else words
    if language == "css":
        in_rule = outer is not None and (outer.kind == "rule" or re.match(r"@(font-face|page)\b", outer.name) is not None)
        if (in_rule and "{" not in words and not words.startswith(("&", ".", "@"))) or _SHORT_RULES.match(words):
            return False, words.rstrip("; ") + ";"
        return False, words if words.endswith("}") else words.rstrip("{ ") + " {\n}"
    if language in _BRACED:
        return _typed_braced(found, outer, words, language)
    if language == "bash":
        return _typed_bash(found, outer, words)
    branch = _BRANCHES[language].match(words) is not None
    if language == "python":
        if _BLOCKS[language].match(words) and not _has_body(words):
            # A soft word such as "match" may also be a name.
            if re.match(r"(match|case)\s*[=.(\[]", words) and not words.endswith(":"):
                return False, words
            body = "\n    case _:\n        pass" if words.startswith("match") else "\n    pass"
            words = words.rstrip(": ") + ":" + body + ("\nexcept Exception:\n    pass" if re.match(r"try\b", words) else "")
        return branch, words
    if re.match(r"(case|default)\b", words):
        return True, words if ":" in words else words + ":"
    method = outer is not None and outer.kind == "class" and re.match(r"[\w\s*#]+\([^)]*\)$", words) is not None
    if (_BLOCKS[language].match(words) or method) and not words.endswith("}"):
        whole = words.rstrip("{ ") + " {\n}"
        return branch, whole + (" while (false);" if re.match(r"do\b", words) else " catch (error) {\n}" if re.match(r"try\b", words) else "")
    # The sign at the end follows the habit of the file.
    without = ";" not in found.text and any(one.kind in ("statement", "variable", "import") for one in found.all())
    if not words.endswith((";", "}")) and not without:
        words += ";"
    return branch, words


# Say whether a Python line has something behind the sign that opens its block.
def _has_body(words: str) -> bool:
    depth, quote = 0, ""
    for number, sign in enumerate(words):
        if quote:
            quote = "" if sign == quote else quote
        elif sign in "'\"":
            quote = sign
        elif sign in "([{":
            depth += 1
        elif sign in ")]}":
            depth -= 1
        elif sign == ":" and not depth and words[number + 1 : number + 2] != "=":
            return bool(words[number + 1 :].strip())
    return False


# Read the first line of a block as it was typed: without the sign that opens the block.
def typed_head(language: str, words: str) -> str:
    if language == "bash":
        return re.sub(r"\s*(;?\s*\b(then|do)|\{|(?<=\s)in)$" if words.startswith("case ") else r"\s*(;?\s*\b(then|do)|\{)$", "", words.rstrip()).rstrip("; ")
    return words.rstrip().rstrip(":" if language == "python" else "{").rstrip()


# ---- putting in ----


# Say how many line breaks stand between a definition and its neighbours here.
def _breaks(found: Pieces, beside: list[Piece], language: str, outer: Piece | None) -> int:
    for before, behind in zip(beside, beside[1:]):
        if before.kind in _DEFINITIONS and behind.kind != "branch":
            room = found.text[before.end : behind.start]
            if not room.strip() and "\n" in room:
                return room.count("\n")
    # Without an example the habits of the language count.
    return 3 if language == "python" and outer is None else 2


# Put words into a piece of code, or into the file, before the row with this number.
# Give what replaces what, and where the new words begin and end in the new text.
def code_patch(found: Pieces, words: str, kind: str, outer: Piece | None, index: int, step: str) -> tuple[list[tuple[int, int, str]], int, int]:
    text, language = found.text, language_in(found, outer)
    beside = content(outer) if outer is not None else found.roots
    index = min(index, len(beside))
    if not _only_branches(found, outer):
        first_branch = next((number for number, one in enumerate(beside) if one.kind == "branch"), len(beside))
        if kind == "branch":
            if outer is None:
                raise NoPlace("A branch needs its block")
            return _branch_patch(found, words, outer, beside, max(index, first_branch), language)
        if first_branch < index < len(beside):
            raise NoPlace("Between branches only another branch fits")
        # The branches do not belong to the first block.
        beside = beside[:first_branch]
        index = min(index, len(beside))
    begin, end = outer.spans["inside"] if outer is not None else (0, len(text))
    while index < len(beside) and ((index and remark_of(found, beside[index - 1]) is beside[index]) or (not index and outer is not None and _is_remark_of_head(found, beside[0], begin))):
        index += 1
    # The comments above a row stay with it.
    if index < len(beside):
        index -= len(comments_above(found, beside[index]))
    own = indent_of(found, outer) if outer is not None else ""
    ends = [begin, *(one.end for one in beside)]
    rooms = [text[ends[number] : one.start] for number, one in enumerate(beside)]
    first = next((one for one, room in zip(beside, rooms) if "\n" in room or (outer is None and one is beside[0])), None)
    if language == "cpp":
        # Words such as "public:" stand further left than the rows below them.
        marks = _ACCESS.match(words) is not None
        first = next((one for one, room in zip(beside, rooms) if "\n" in room and (_ACCESS.match(text[one.start : one.end]) is not None) == marks), None if not marks and outer is not None else first)
    target = indent_of(found, first) if first is not None else own + step if outer is not None else ""
    words = moved_in(words, "", target)
    declared = language == "css" and kind == "declaration"
    if declared and (outer is None or outer.kind not in ("rule", "at-rule")):
        raise NoPlace("A property belongs into a rule")
    if declared and not words.endswith(";"):
        words += ";"
    before, behind = beside[index - 1] if index else None, beside[index] if index < len(beside) else None
    # The declaration before needs its sign now.
    sign = ";" if declared and before is not None and before.kind == "declaration" and not text[before.start : before.end].endswith(";") else ""
    commas = _with_commas(found, outer)
    if commas and before is not None and before.kind != "comment" and not text[before.start : before.end].endswith((",", "}", ";")):
        sign = ","
    if outer is not None and beside and not any("\n" in room for room in rooms):
        if declared:
            return _inline_patch(words, sign, before, behind, begin)
        return _opened(found, words, beside, index, begin, end, target, own, language, commas)
    breaks = _breaks(found, beside, language, outer)
    defined = kind in _DEFINITIONS
    # Say what stands between two rows, one of which is new.
    room = lambda other: "\n" * (breaks if defined or (other is not None and other.kind in _DEFINITIONS) else 1) + target
    if behind is not None:
        at = ends[index]
        old = text[at : behind.start]
        if old.strip() or (before is not None and "\n" not in old):
            raise NoPlace("This row stands in one line with others. The button Text leads to it.")
        # The row that comments speak about decides about the empty lines.
        next_row = next((one for one in beside[index:] if one.kind != "comment"), behind)
        after = room(next_row) if defined or next_row.kind in _DEFINITIONS or before is None else old
        lead = "\n" + target if before is None and outer is not None else old if before is None else sign + room(before)
        return [(at, behind.start, lead + words + after)], at + len(lead), at + len(lead) + len(words)
    if before is not None:
        lead = sign + room(before)
        return [(before.end, before.end, lead + words)], before.end + len(lead), before.end + len(lead) + len(words)
    if text[begin:end].strip():
        raise NoPlace("What is in this row is not understood. The button Text leads to it.")
    if outer is None:
        return [(0, len(text), words + "\n")], 0, len(words)
    lead = "\n" + target
    return [(begin, end, lead + words + "\n" + own)], begin + len(lead), begin + len(lead) + len(words)


# Say whether a comment stands in the first line of its block.
def _is_remark_of_head(found: Pieces, comment: Piece, begin: int) -> bool:
    return comment.kind == "comment" and "\n" not in found.text[begin : comment.start] and "\n" in found.text[comment.end : comment.end + 2]


# Put a declaration beside others in the same line.
def _inline_patch(words: str, sign: str, before: Piece | None, behind: Piece | None, begin: int) -> tuple[list[tuple[int, int, str]], int, int]:
    if behind is not None:
        return [(behind.start, behind.start, words + " ")], behind.start, behind.start + len(words)
    at, lead = before.end, sign + " "
    return [(at, at, lead + words)], at + len(lead), at + len(lead) + len(words)


# Write a block that stands in one line over several lines, with the new row in it.
def _opened(found: Pieces, words: str, beside: list[Piece], index: int, begin: int, end: int, target: str, own: str, language: str, commas: bool) -> tuple[list[tuple[int, int, str]], int, int]:
    text = found.text
    ends = [begin, *(one.end for one in beside)]
    if any(text[at : one.start].strip() for at, one in zip(ends, beside)):
        raise NoPlace("This row stands in one line with others. The button Text leads to it.")
    rows = [text[one.start : one.end] for one in beside]
    if commas:
        rows = [one if one.endswith((",", "}")) else one + "," for one in rows]
    lead = "\n" + target
    start = begin + sum(len(lead) + len(one) for one in rows[:index]) + len(lead)
    rows.insert(index, words)
    whole = "".join(lead + one for one in rows) + ("" if language == "python" else "\n" + own)
    # Python has no sign at the end of a block, so what follows stays.
    last = beside[-1].end if language == "python" else end
    return [(begin, last, whole)], start, start + len(words)


# Put a branch behind the block or the branch before it.
def _branch_patch(found: Pieces, words: str, outer: Piece, beside: list[Piece], index: int, language: str) -> tuple[list[tuple[int, int, str]], int, int]:
    if "inside" not in outer.spans:
        raise NoPlace(f"“{outer.name}” has no branches")
    own = indent_of(found, outer)
    words = moved_in(words, "", own)
    before = beside[index - 1] if index else None
    if before is not None and before.kind == "branch":
        at = before.end
    elif language in ("python", "bash"):
        remark = remark_of(found, before) if before is not None else None
        at = remark.end if remark is not None else before.end if before is not None else outer.spans["inside"][1]
    else:
        at = outer.spans["inside"][1] + 1
    lead = "\n" + own if language in ("python", "bash") else " "
    return [(at, at, lead + words)], at + len(lead), at + len(lead) + len(words)
