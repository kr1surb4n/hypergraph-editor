# Reads Markdown into the rows of a page. No window code here.

from __future__ import annotations

import re
from typing import Callable

from workspace_shell_dpg.page import Grid, Row, Rule, Span

# How big the letters of the six kinds of headings are.
_SIZES = (1.7, 1.45, 1.25, 1.1, 1.0, 1.0)

# How far each step of a list, a quote or a block of code is moved in.
_STEP = 16.0

_FENCE = re.compile(r"\s{0,3}(`{3,}|~{3,})\s*([\w+#.-]*)[^`]*$")
_HEADING = re.compile(r"\s{0,3}(#{1,6})(?:\s+(.*?))?(?:\s+#+)?\s*$")
_RULE = re.compile(r"\s{0,3}(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$")
_ITEM = re.compile(r"(\s*)([-*+]|\d{1,9}[.)])(?:\s+(.*))?$")
_TASK = re.compile(r"\[([ xX])\]\s+(.*)$")
_DELIMITER = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")

# What stands inside a line. The lengths are limited, so that thousands of open signs take no time.
_INSIDE = re.compile(
    r"(?P<escape>\\[!-/:-@\[-`{-~])"
    r"|(?P<code>(?<!`)(?P<ticks>`{1,3})(?!`)(?P<inner>.{1,400}?)(?<!`)(?P=ticks)(?!`))"
    r"|!?\[(?P<link>[^\[\]]{0,400})\]\((?P<to>[^()\s]{0,400})(?:\s+\"[^\"]{0,200}\")?\)"
    r"|\[\[(?P<wiki>[^\[\]]{1,200})\]\]"
    r"|<(?P<address>(?:https?://|mailto:)[^<>\s]{1,400})>"
    r"|(?P<bold>\*\*(?=\S)(?P<bold1>.{1,400}?)(?<=\S)\*\*(?!\*)|(?<!\w)__(?=\S)(?P<bold2>.{1,400}?)(?<=\S)__(?!\w))"
    r"|(?P<soft>\*(?=[^\s*])(?P<soft1>[^*]{1,400}?)(?<=\S)\*(?!\*)|(?<!\w)_(?=[^\s_])(?P<soft2>[^_]{1,400}?)(?<=\S)_(?!\w))"
    r"|~~(?=\S)(?P<struck>.{1,400}?)(?<=\S)~~"
)


# Read the signs inside a line. Words around them give their style on.
def spans_of(text: str, style: str = "text", font: str = "plain", depth: int = 0) -> list[Span]:
    if depth > 4:
        return [Span(text, style, font)]
    found, last = [], 0
    for one in _INSIDE.finditer(text):
        found.append(Span(text[last : one.start()], style, font))
        last = one.end()
        inside = one.groupdict()
        if inside["escape"]:
            found.append(Span(inside["escape"][1], style, font))
        elif inside["code"]:
            found.append(Span(inside["inner"], "code", "mono"))
        elif inside["link"] is not None:
            # A link without words is known by where it leads.
            found += spans_of(inside["link"], "link", font, depth + 1) if inside["link"] else [Span(inside["to"], "link", font)]
        elif inside["wiki"] or inside["address"]:
            found.append(Span((inside["wiki"] or inside["address"]).rsplit("|", 1)[-1], "link", font))
        elif inside["bold"]:
            found += spans_of(inside["bold1"] or inside["bold2"], style, "bold", depth + 1)
        elif inside["soft"]:
            found += spans_of(inside["soft1"] or inside["soft2"], style, "soft" if font == "plain" else font, depth + 1)
        else:
            found += spans_of(inside["struck"], "dim", font, depth + 1)
    found.append(Span(text[last:], style, font))
    return [span for span in found if span.text]


# Split a row of a table into the words of its cells.
def _cells(line: str) -> list[str]:
    line = line.strip().removeprefix("|")
    # A sign that is written with a backslash belongs to the words.
    parts = re.split(r"(?<!\\)\|", line)
    if parts and not parts[-1].strip():
        parts.pop()
    return ["".join(span.text for span in spans_of(part.strip().replace("\\|", "|"))) for part in parts]


# Read a text into blocks. The given function colours code in a language and gives its lines.
def read_markdown(text: str, colour: Callable[[str, str], list[tuple[Span, ...]]]) -> list[Row | Rule | Grid]:
    lines, blocks, at = text.split("\n"), [], 0
    # Words that go on over several lines, and how they stand on the page.
    words: list[str] = []
    look: dict = {}
    # The columns at which the lists around this line began.
    steps: list[int] = []
    gap = 0.0

    # Turn the collected words into a row.
    def finish() -> None:
        nonlocal gap
        if words:
            mark = look.get("mark", ())
            spans = (*mark, *spans_of(" ".join(words), look.get("style", "text"), look.get("font", "plain")))
            blocks.append(Row(spans, look.get("size", 1.0), look.get("indent", 0.0), look.get("hang", 0.0), look.get("above", gap)))
            words.clear()
            gap = 0.0
        look.clear()

    # Add rows of code on a darker ground.
    def add_code(source: list[str], language: str, indent: float) -> None:
        nonlocal gap
        for number, spans in enumerate(colour("\n".join(source), language)):
            blocks.append(Row(spans, 1.0, indent + 6.0, 0.0, 6.0 if not number else 0.0, shaded=True))
        gap = 6.0

    # Facts about the text may stand at its top, between two lines.
    if lines[0].strip() == "---" and "---" in (line.strip() for line in lines[1:40]):
        end = next(number for number, line in enumerate(lines[1:], 1) if line.strip() == "---")
        add_code(lines[1:end], "yaml", 0.0)
        at = end + 1
    while at < len(lines):
        line = lines[at].expandtabs(4)
        at += 1
        fence, heading, item = _FENCE.match(line), _HEADING.match(line), _ITEM.match(line)
        inner = _STEP * len(steps)
        if not line.strip():
            finish()
            gap = 7.0
        elif fence:
            finish()
            sign, source = fence[1], []
            while at < len(lines) and not (lines[at].strip().startswith(sign) and not lines[at].strip().strip(sign[0])):
                source.append(lines[at])
                at += 1
            at += 1
            add_code(source, fence[2], inner)
        elif words and not look.get("mark") and re.fullmatch(r"\s{0,3}(=+|-+)\s*", line):
            # A line below words makes them a heading.
            look.update(size=_SIZES[0 if "=" in line else 1], font="bold", style="heading", above=10.0)
            finish()
        elif heading:
            finish()
            steps.clear()
            size = _SIZES[len(heading[1]) - 1]
            words.append(heading[2] or "")
            look.update(size=size, font="bold", style="heading", above=10.0)
            finish()
        elif _RULE.match(line):
            finish()
            steps.clear()
            blocks.append(Rule())
        elif line.lstrip().startswith(">") and not (words and look.get("mark")):
            finish()
            signs = re.match(r"(?:\s*>)+", line)[0].count(">")
            said = [line.lstrip(" >")]
            while at < len(lines) and lines[at].lstrip().startswith(">") and lines[at].strip(" >"):
                said.append(lines[at].lstrip(" >"))
                at += 1
            words += [one for one in said if one]
            look.update(style="quote", indent=_STEP * min(signs, 8), above=gap)
            finish()
        elif "|" in line and at < len(lines) and "|" in lines[at] and _DELIMITER.match(lines[at][:2000]):
            finish()
            rows = [_cells(line)]
            at += 1
            while at < len(lines) and "|" in lines[at] and lines[at].strip():
                rows.append(_cells(lines[at]))
                at += 1
            count = max(1, len(rows[0]))
            blocks.append(Grid(tuple(tuple((row + [""] * count)[:count]) for row in rows), above=6.0))
            gap = 6.0
        elif item and not (words and not look.get("mark") and item[2][0].isdigit() and item[2][:-1] != "1"):
            finish()
            column = len(item[1])
            while steps and steps[-1] >= column + 1:
                steps.pop()
            if not steps or column > steps[-1]:
                steps.append(column)
            mark, said = item[2] if item[2][0].isdigit() else "•", item[3] or ""
            task = _TASK.match(said)
            if task:
                mark, said = "☐" if task[1] == " " else "☑", task[2]
            words.append(said)
            look.update(mark=(Span(f"{mark} ", "text"),), indent=_STEP * min(len(steps), 12) - 8.0, hang=12.0, above=gap or 2.0)
        elif line.startswith("    ") and not words and not steps:
            source = [line[4:]]
            while at < len(lines) and (lines[at].startswith(("    ", "\t")) or not lines[at].strip()):
                source.append(lines[at].expandtabs(4)[4:])
                at += 1
            while source and not source[-1].strip():
                source.pop()
            add_code(source, "", 0.0)
        else:
            if not words:
                if not line.startswith(" "):
                    # Words at the left side after an empty line end the list.
                    steps.clear()
                look.update(indent=_STEP * len(steps), above=gap)
            words.append(line.strip())
            # Two spaces or a backslash at the end ask for a new line.
            if line.endswith("  ") or line.endswith("\\"):
                words[-1] = words[-1].removesuffix("\\")
                kept = {"indent": look.get("indent", 0.0) + look.get("hang", 0.0), "above": 0.0}
                finish()
                look.update(kept)
    finish()
    return blocks
