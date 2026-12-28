# Finds numbers in what a program says, so that they can be shown as a meter. No window code here.

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable

# More letters than this in one line are not searched.
MOST_LETTERS = 2000

_NUMBER = r"[-+]?\d[\d.,]*"
_UNIT = r"%|[^\W\d_°]*°?[^\W\d_]*(?:/[^\W\d_]+)?"
_PLAIN = re.compile(rf"({_NUMBER})({_UNIT})")
_PAIR = re.compile(rf"({_NUMBER})/({_NUMBER})({_UNIT})")
_NAMED = re.compile(r"([^\W\d]\w*)[:=](.+)")
# Units that may stand apart from their number.
_APART = re.compile(r"%|[kKMGTP]?i?[Bb](/s)?|[kKMGTP]?bit/s|°?[CF]|[mµ]?s|[kMG]?Hz|[mk]?[WVA]|rpm|dB|dBm|/s")


@dataclass(frozen=True)
class Value:
    # One number as it was said, its name, and the most there can be when that is known.
    number: float
    shown: str
    label: str = ""
    most: float | None = None


# Turn the letters of a number into a number, or None when they are none, such as a version.
def _number(text: str) -> float | None:
    text = text.rstrip(".,")
    # Commas before every three digits only make a number easier to read; otherwise one is a decimal point.
    if re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        return None
    return number if math.isfinite(number) else None


# Read one word as a number with its unit, and perhaps how much there can be: (number, most, unit).
def _read_word(word: str) -> tuple[float, float | None, str] | None:
    pair = _PAIR.fullmatch(word)
    if pair:
        number, most = _number(pair[1]), _number(pair[2])
        return (number, most if most is not None and most > 0 else None, pair[3]) if None not in (number, most) else None
    plain = _PLAIN.fullmatch(word)
    number = _number(plain[1]) if plain else None
    # A nought followed by letters is a code, not an amount.
    if number is None or re.fullmatch(r"0[xXbB]\w+", word):
        return None
    return number, 100.0 if plain[2] == "%" else None, plain[2]


# Find the number that a line is about, or None. A percentage wins, then a pair, then the first number.
@lru_cache(maxsize=8192)
def read_value(line: str) -> Value | None:
    words = []
    for word in line[:MOST_LETTERS].split():
        word = word.strip("()[]{};,").rstrip(".:")
        named = _NAMED.fullmatch(word)
        # Something like temp:45 is a name and a number.
        if named and _read_word(named[2]):
            words += [named[1], named[2]]
        elif word:
            words.append(word)
    best = None
    for place, word in enumerate(words):
        found = _read_word(word)
        if found is None:
            continue
        number, most, unit = found
        shown, length, rank = word, 1, 2
        # A number may be followed by how much there can be.
        if most is None and not unit and len(words) > place + 2 and words[place + 1] in ("of", "/"):
            second = _read_word(words[place + 2])
            if second is not None and second[0] > 0:
                most, unit, length = second[0], second[2], 3
                shown = f"{word} {words[place + 1]} {words[place + 2]}"
        if not unit and len(words) > place + length and _APART.fullmatch(words[place + length]):
            unit = words[place + length]
            shown, length = f"{shown}{'' if unit == '%' else ' '}{unit}", length + 1
            most = 100.0 if unit == "%" and most is None else most
        rank = 0 if unit == "%" else 1 if most is not None else 2
        if best is None or rank < best[0]:
            before, after = words[:place], words[place + length :]
            best = (rank, Value(number, shown, " ".join(before or after), most))
    return best[1] if best else None


# Read all numbers in some lines, one for each line that has one.
def values_in(lines: Iterable[str]) -> list[Value]:
    return [value for value in map(read_value, lines) if value is not None]


# Give the latest number of every name, in the order in which the names came first.
def latest(lines: Iterable[str]) -> list[Value]:
    return list({value.label: value for value in values_in(lines)}.values())


# Find the end of the scale: what is known, or the highest number seen.
def end_of_scale(value: Value, seen: Iterable[Value]) -> float:
    return value.most or max((abs(one.number) for one in seen), default=0.0) or 1.0
