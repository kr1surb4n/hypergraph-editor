# Suggests words while a row of code is typed: words of the language, names of the file, properties of CSS.

from __future__ import annotations

import re
from collections import Counter

from hypergraph_library.pieces import Pieces

KEYWORDS = {
    "c": "auto break case char const continue default do double else enum extern float for goto if inline int long register return short signed sizeof static struct switch typedef union unsigned void volatile while NULL".split(),
    "cpp": "auto bool break case catch char class const constexpr continue default delete do double else enum explicit extern false final float for friend if inline int long namespace new noexcept nullptr operator override private protected public return short signed sizeof static struct switch template this throw true try typedef typename union unsigned using virtual void while".split(),
    "java": "abstract boolean break byte case catch char class continue default do double else enum extends false final finally float for if implements import instanceof int interface long new null package private protected public record return short static super switch synchronized this throw throws true try var void while".split(),
    "rust": "as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while".split(),
    "bash": "break case continue declare do done echo elif else esac exit export fi for function if in local printf read return select set shift source test then trap unset until while".split(),
    "python": "and as assert async await break class continue def del elif else except finally for from global if import in is lambda match case None nonlocal not or pass raise return True False try while with yield self print len range list dict set str int float isinstance enumerate sorted super".split(),
    "javascript": "async await break case catch class const continue default delete do else export extends false finally for function if import in instanceof let new null of return static super switch this throw true try typeof undefined var void while yield console document window Math JSON Object Array Promise addEventListener querySelector getElementById".split(),
}

# The properties of CSS, the common ones first, with the usual values of some.
_VALUES = {
    "color": "var( rgb( hsl( white black transparent currentColor red green blue gray",
    "background": "var( none url( linear-gradient( white black transparent",
    "background-color": "var( rgb( hsl( white black transparent currentColor",
    "display": "flex grid block inline-block inline none contents",
    "position": "relative absolute fixed sticky static",
    "margin": "0 auto", "padding": "0", "border": "none 1px solid", "width": "100% auto max-content min-content fit-content", "height": "100% auto 100vh",
    "font-size": "1rem 16px small medium large", "font-weight": "bold normal 400 600", "font-family": "sans-serif serif monospace system-ui", "font-style": "italic normal",
    "text-align": "center left right justify", "text-decoration": "none underline line-through", "text-transform": "uppercase lowercase capitalize none",
    "flex-direction": "row column row-reverse column-reverse", "flex-wrap": "wrap nowrap",
    "justify-content": "center space-between space-around space-evenly flex-start flex-end", "align-items": "center stretch flex-start flex-end baseline",
    "align-self": "center stretch flex-start flex-end", "overflow": "hidden auto scroll visible", "overflow-x": "hidden auto scroll", "overflow-y": "hidden auto scroll",
    "cursor": "pointer default grab text not-allowed", "box-sizing": "border-box content-box", "visibility": "hidden visible", "white-space": "nowrap pre pre-wrap normal",
    "border-style": "solid dashed dotted none", "border-collapse": "collapse separate", "list-style": "none disc decimal", "object-fit": "cover contain fill none",
    "pointer-events": "none auto", "user-select": "none auto text", "vertical-align": "middle top bottom baseline", "float": "left right none", "clear": "both left right",
    "background-size": "cover contain auto", "background-repeat": "no-repeat repeat repeat-x repeat-y", "background-position": "center top bottom left right",
    "text-overflow": "ellipsis clip", "resize": "none both vertical horizontal", "outline": "none", "word-break": "break-word break-all normal",
}  # fmt: skip
PROPERTIES = [*_VALUES, *(
    "top right bottom left margin-top margin-right margin-bottom margin-left padding-top padding-right padding-bottom padding-left border-radius border-color border-width "
    "border-top border-right border-bottom border-left min-width max-width min-height max-height line-height letter-spacing gap row-gap column-gap flex flex-grow flex-shrink "
    "flex-basis order grid-template-columns grid-template-rows grid-template-areas grid-column grid-row grid-area opacity z-index box-shadow text-shadow transform transition "
    "animation content fill stroke stroke-width filter inset aspect-ratio background-image list-style-type accent-color place-items"
).split()]  # fmt: skip


# Find the word that ends at a place.
def _begun(words: str, column: int) -> str:
    return re.search(r"[\w-]*$", words[:column])[0]


# Say whether a place lies in a string or in a comment.
def _in_words(before: str, language: str) -> bool:
    bare = re.sub(r"\\.", "", before)
    bare = re.sub(r"\"[^\"]*\"|'[^']*'|`[^`]*`", "", bare)
    return any(sign in bare for sign in ("\"'#" if language in ("python", "bash") else "\"'`")) or ("//" in bare and language != "python" and language != "bash")


# Suggest words for a place in a typed row, the best ones first.
def suggest_code(words: str, column: int, found: Pieces, language: str) -> list[str]:
    before = words[:column]
    if language == "css":
        return _suggest_css(before, column)
    begun = re.search(r"[\w$]*$", before)[0]
    if not begun or begun[0].isdigit() or language not in KEYWORDS or _in_words(before, language):
        return []
    # Names that are used often are likely to be meant again.
    names = Counter(re.findall(r"[A-Za-z_$][\w$]*", found.text))
    known = [name for name, _count in names.most_common() if name not in KEYWORDS[language]]
    # Behind a point stands a name and no word of the language.
    able = known if before[: len(before) - len(begun)].endswith(".") else [*known, *KEYWORDS[language]]
    fitting = [one for one in able if one.startswith(begun)]
    return [] if begun in fitting and begun in KEYWORDS[language] or fitting == [begun] else [one for one in fitting if one != begun]


# Suggest properties, and behind the colon their values.
def _suggest_css(before: str, column: int) -> list[str]:
    begun = _begun(before, column)
    name, colon, _value = before.partition(":")
    if colon:
        able = _VALUES.get(name.strip(), "").split() + ["inherit", "initial", "unset"] * bool(begun)
    else:
        able = PROPERTIES if begun and before.strip() == begun else []
    fitting = [one for one in able if one.startswith(begun)]
    return [] if begun in fitting and len(fitting) == 1 else [one for one in fitting if one != begun]


# Put a suggested word in the place of what was typed of it. Give the new words and the place of the cursor.
def taken_code(words: str, column: int, word: str, language: str) -> tuple[str, int]:
    begun = _begun(words, column) if language == "css" else re.search(r"[\w$]*$", words[:column])[0]
    start = column - len(begun)
    # A property is followed by its value.
    if language == "css" and ":" not in words[:column] and not words[column:].lstrip().startswith(":"):
        word += ": "
    return words[:start] + word + words[column:], start + len(word)
