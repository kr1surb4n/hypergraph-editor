# Suggests names of elements, attributes and values while a tag is typed.

from __future__ import annotations

import re

from hypergraph_library.pieces import Pieces

# The names of elements, the common ones first.
ELEMENTS = (
    "div span p a ul ol li h1 h2 h3 h4 h5 h6 img button input label form table tr td th thead tbody tfoot section article header footer nav main aside "
    "select option textarea strong em b i u small code pre br hr blockquote figure figcaption video audio source canvas iframe details summary dialog "
    "dl dt dd fieldset legend datalist optgroup output progress meter time mark sub sup abbr cite kbd samp var del ins template slot picture svg "
    "caption col colgroup html head body title meta link style script noscript base address area map embed object track wbr"
).split()

# Attributes that every element can have.
EVERYWHERE = "class id style title hidden lang dir tabindex role aria-label aria-hidden aria-describedby data- draggable contenteditable accesskey onclick".split()

_MEDIA = "src controls autoplay loop muted preload"

# Attributes that belong to some elements, the common ones first.
FITTING = {name: words.split() for name, words in {
    "a": "href target rel download hreflang type", "img": "src alt width height loading srcset sizes decoding", "link": "rel href type media sizes as crossorigin integrity",
    "script": "src type async defer crossorigin integrity nomodule", "style": "media type", "meta": "name content charset http-equiv property", "html": "lang",
    "form": "action method enctype target autocomplete novalidate name", "button": "type disabled name value form onclick", "label": "for",
    "input": "type name value placeholder required disabled checked readonly min max step pattern maxlength minlength autocomplete autofocus list multiple accept",
    "select": "name required disabled multiple size", "option": "value selected disabled label", "optgroup": "label disabled",
    "textarea": "name rows cols placeholder required disabled readonly maxlength wrap", "td": "colspan rowspan headers", "th": "colspan rowspan scope headers",
    "col": "span", "colgroup": "span", "ol": "type start reversed", "li": "value", "iframe": "src width height title loading allow allowfullscreen sandbox",
    "video": _MEDIA + " width height poster", "audio": _MEDIA, "source": "src srcset type media sizes", "track": "src kind srclang label default",
    "canvas": "width height", "details": "open name", "dialog": "open", "time": "datetime", "progress": "value max", "meter": "value min max low high optimum",
    "blockquote": "cite", "base": "href target", "area": "href alt shape coords target", "map": "name", "embed": "src type width height", "object": "data type width height",
    "output": "for name", "slot": "name", "fieldset": "disabled name", "svg": "viewBox width height fill stroke xmlns", "del": "datetime cite", "ins": "datetime cite",
}.items()}  # fmt: skip

# These stand alone, without a value.
ALONE = set("hidden async defer nomodule disabled required checked readonly multiple selected autofocus novalidate reversed controls autoplay loop muted allowfullscreen default open".split())

# The usual values of attributes. An element's own ones are found as "element attribute".
VALUES = {name: words.split() for name, words in {
    "input type": "text checkbox radio button submit number email password date time file search tel url range color hidden month week datetime-local reset image",
    "button type": "button submit reset", "script type": "module text/javascript application/json importmap", "ol type": "1 a A i I", "style type": "text/css",
    "link rel": "stylesheet icon preload canonical manifest preconnect alternate", "a rel": "noopener noreferrer nofollow external", "target": "_blank _self _parent _top",
    "method": "get post dialog", "enctype": "multipart/form-data application/x-www-form-urlencoded text/plain", "loading": "lazy eager", "decoding": "async sync auto",
    "autocomplete": "on off name email username current-password new-password one-time-code", "dir": "ltr rtl auto", "lang": "en pl de fr es it uk", "charset": "utf-8",
    "meta name": "viewport description author keywords theme-color robots", "scope": "col row colgroup rowgroup", "preload": "none metadata auto", "wrap": "soft hard off",
    "kind": "subtitles captions chapters metadata", "crossorigin": "anonymous use-credentials", "draggable": "true false", "contenteditable": "true false",
    "aria-hidden": "true false", "shape": "rect circle poly default", "as": "script style font image fetch",
    "role": "button navigation main dialog alert tab tablist tabpanel menu menuitem list listitem img search status",
}.items()}  # fmt: skip


# Find out what is typed at a place: the element, the attribute whose value it is, and where the word begins. None means nothing to suggest.
def _place(words: str, column: int) -> tuple[str, str | None, int] | None:
    before = words[:column]
    quote, opened, tag = "", 0, -1
    for number, sign in enumerate(before):
        if quote:
            quote = "" if sign == quote else quote
        elif tag >= 0 and sign in "\"'":
            quote, opened = sign, number
        elif sign == "<":
            tag = number
        elif sign == ">":
            tag = -1
    if tag < 0 or before[tag + 1 : tag + 2] in ("/", "!"):
        return None
    name = re.match(r"[\w:.-]*", words[tag + 1 :])[0]
    if quote:
        attribute = re.search(r"([\w:.-]+)\s*=\s*$", before[:opened])
        if attribute is None:
            return None
        # A class is one word among several; every other value counts as a whole.
        start = max(before.rfind(" ") + 1, opened + 1) if attribute[1].lower() == "class" else opened + 1
        return name, attribute[1].lower(), start
    word = re.search(r"[\w:.-]*$", before)
    start = word.start()
    if start == tag + 1:
        return "", None, start
    # Behind a sign for a value without quotes nothing is suggested.
    return (name, None, start) if before[:start].endswith((" ", "\t", '"', "'")) else None


# List the names that this page and its styles use: classes or ids.
def _names(found: Pieces, attribute: str) -> list[str]:
    names: set[str] = set()
    sign = "." if attribute == "class" else "#"
    for piece in found.all():
        if piece.kind == "attribute" and piece.name.lower() == attribute and "value" in piece.spans:
            first, last = piece.spans["value"]
            names.update(found.text[first:last].split())
        elif piece.kind == "rule" and "name" in piece.spans:
            first, last = piece.spans["name"]
            names.update(re.findall(rf"{re.escape(sign)}([A-Za-z_][\w-]*)", found.text[first:last]))
    return sorted(names)


# Suggest words for a place in a typed row, the best ones first.
def suggest(words: str, column: int, found: Pieces) -> list[str]:
    place = _place(words, column)
    if place is None:
        return []
    name, attribute, start = place
    begun = words[start:column]
    if attribute is None and not name:
        able = ELEMENTS
    elif attribute is None:
        used = set(re.findall(r"([\w:.-]+)\s*(?==)", words)) | set(words.split())
        able = [one for one in [*FITTING.get(name.lower(), ()), *EVERYWHERE] if one not in used or one == begun]
    elif attribute == "class":
        others = words[words.rfind('"', 0, start) + 1 :].split('"')[0].split()
        able = [one for one in _names(found, "class") if one not in others or one == begun]
    elif attribute in ("for", "aria-describedby", "aria-labelledby", "list"):
        able = _names(found, "id")
    elif attribute == "href":
        able = [f"#{one}" for one in _names(found, "id")] if name.lower() in ("a", "area") else []
    else:
        able = VALUES.get(f"{name.lower()} {attribute}") or VALUES.get(attribute, [])
    fitting = [one for one in dict.fromkeys(able) if one.lower().startswith(begun.lower())]
    # A word that is complete already needs no help.
    return [] if begun in fitting else fitting


# Put a suggested word in the place of what was typed of it. Give the new words and the place of the cursor.
def taken(words: str, column: int, word: str) -> tuple[str, int]:
    place = _place(words, column)
    if place is None:
        return words, column
    name, attribute, start = place
    end = column + len(re.match(r"[^\s\"'<>=]*", words[column:])[0])
    if attribute is not None and attribute != "class":
        # The whole value is replaced.
        end = start + len(re.match(r"""[^"']*""", words[start:])[0])
    if attribute is not None or not name or word in ALONE or word.endswith("-"):
        return words[:start] + word + words[end:], start + len(word)
    if words[end:].lstrip().startswith("="):
        return words[:start] + word + words[end:], start + len(word)
    return words[:start] + word + '=""' + words[end:], start + len(word) + 2
