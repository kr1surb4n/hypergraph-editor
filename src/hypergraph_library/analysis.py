# Says in plain words what HyperNetX and XGI find out about a hypergraph. Both are loaded only here, and only when they are needed.

from __future__ import annotations

import json
import random
import sys
import warnings
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from hypergraph_library.code_links import FROM_CODE, links_in, sentences, with_code
from hypergraph_library.model import GROUP, NotPossible
from hypergraph_library.whole import Whole

# Looking at all ways, and for close groups, takes long: for so many things a few seconds.
MOST_FOR_WAYS, MOST_FOR_GROUPS = 1500, 500
# So many names stand in one sentence, and so many sentences of one kind are said.
MOST_NAMES, MOST_ALIKE = 6, 4

INSTALL = "The analysis needs two more libraries. Install them with: pip install hypernetx xgi"


@dataclass(frozen=True)
class Finding:
    # One sentence, and the things and relations it speaks of.
    kind: str
    words: str
    things: tuple[str, ...] = ()
    relations: tuple[str, ...] = ()
    # The number that matters in it, for programs that read this.
    number: float = 0


# Load the two libraries, or say how to get them.
def _load() -> tuple[Any, Any, Callable, Callable]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import hypernetx
            import xgi
            from hypernetx.algorithms import kumar, s_betweenness_centrality
    except ModuleNotFoundError as error:
        raise NotPossible(f"{INSTALL} ({error})") from None
    except ImportError as error:
        raise NotPossible(f"The installed HyperNetX or XGI is not one that this works with (tried: HyperNetX 2.4, XGI 1.1): {error}") from None
    return hypernetx, xgi, s_betweenness_centrality, kumar


# Say a number with its word.
def _count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


# Name some things in one line.
def _names(whole: Whole, ids: Iterable[str], most: int = MOST_NAMES) -> str:
    ids = list(ids)
    more = f" and {len(ids) - most} more" if len(ids) > most else ""
    return ", ".join(" ".join(whole.name_of(one).split())[:40] or "(no name)" for one in ids[:most]) + more


# Say everything that is worth saying about a hypergraph.
def analyse(whole: Whole) -> list[Finding]:
    edges = {name: list(dict.fromkeys(edge.ends)) for name, edge in whole.edges.items() if edge.ends}
    if not edges:
        return [Finding("size", "Nothing is joined here yet.")]
    hypernetx, xgi, betweenness, kumar = _load()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        findings = [_size(whole, edges)]
        # A group around everything is only a frame, and would hide all the rest.
        things = {end for ends in edges.values() for end in ends}
        every = [name for name in edges if whole.edges[name].kind == GROUP and len(edges[name]) == len(things)]
        if len(things) > 3 and len(edges) - len(every) > 1 and every:
            words = ", ".join(f"“{whole.name_of(name)}”" for name in every[:MOST_NAMES])
            findings.append(Finding("all", f"{words} join{'s' if len(every) == 1 else ''} all of them, so {'it is' if len(every) == 1 else 'they are'} left out of what follows.", relations=tuple(every)))
            edges = {name: ends for name, ends in edges.items() if name not in every}
        graph = xgi.Hypergraph(edges)
        findings += [*_parts(whole, graph, xgi), *_most(whole, graph)]
        findings += _between(whole, edges, graph, hypernetx, xgi, betweenness)
        findings += _close(whole, edges, graph, hypernetx, xgi, kumar)
        findings += _repeated(whole, edges, graph)
    return findings


# Say what stands out in a folder with its code: first the code, then everything that is joined.
def analyse_with_code(whole: Whole, folder: Path) -> list[Finding]:
    links = links_in(folder)
    said = [Finding(kind, words, things) for kind, words, things in sentences(links)]
    if not links.uses:
        # Files without connections are only worth a word when nothing else is there to say.
        return said + analyse(whole)
    try:
        # That two files use each other was said as a circle already.
        return said + [one for one in analyse(with_code(whole, links)) if one.kind != "same" or not all(name.startswith(FROM_CODE) for name in one.relations)]
    except NotPossible as reason:
        # What is said about the code needs no other library.
        return [*said, Finding("less", str(reason))]


# Say how much there is.
def _size(whole: Whole, edges: dict[str, list[str]]) -> Finding:
    things = {end for ends in edges.values() for end in ends}
    groups = sum(whole.edges[name].kind == GROUP for name in edges)
    what = [_count(len(edges) - groups, "relation")] * (len(edges) > groups) + [_count(groups, "group")] * (groups > 0)
    biggest = max(edges, key=lambda name: len(edges[name]))
    more = f" The biggest one, “{whole.name_of(biggest)}”, joins {len(edges[biggest])} things." if len(edges[biggest]) > 2 else ""
    joined = "is" if len(things) == 1 else "are"
    return Finding("size", f"{_count(len(things), 'thing')} {joined} joined by {' and '.join(what)}.{more}", relations=(biggest,) if more else (), number=len(things))


# Say whether everything hangs together.
def _parts(whole: Whole, graph: Any, xgi: Any) -> list[Finding]:
    parts = sorted(xgi.connected_components(graph), key=len, reverse=True)
    if len(parts) == 1:
        return [Finding("parts", "Everything hangs together: from each thing a way leads to all others.", number=1)]
    first = set(parts[0])
    outside = [one for one in graph.nodes if one not in first]
    return [Finding("parts", f"It falls into {len(parts)} parts that nothing joins. The biggest has {_count(len(first), 'thing')}; outside of it: {_names(whole, outside)}.", tuple(outside), number=len(parts))]


# Say what stands in the most relations, when something stands out.
def _most(whole: Whole, graph: Any) -> list[Finding]:
    degrees = graph.nodes.degree.asdict()
    most = max(degrees.values())
    first = [one for one, number in degrees.items() if number == most]
    if most < 3 or len(first) > 3:
        return []
    return [Finding("most", f"{_names(whole, first)} {'is' if len(first) == 1 else 'are'} joined most: in {most} relations{' each' if len(first) > 1 else ''}.", tuple(first), number=int(most))]


# Say what holds the most together, and what would happen without it.
def _between(whole: Whole, edges: dict[str, list[str]], graph: Any, hypernetx: Any, xgi: Any, betweenness: Callable) -> list[Finding]:
    count = len(graph.nodes)
    if count > MOST_FOR_WAYS:
        return [Finding("left out", f"What holds the most together was not looked for: that takes too long for {count} things (up to {MOST_FOR_WAYS}).")]
    findings = []
    values = {str(name): float(value) for name, value in betweenness(hypernetx.Hypergraph(edges), s=1, edges=False).items()}
    top = max(values.values(), default=0.0)
    before = len(list(xgi.connected_components(graph)))
    ranked = sorted((name for name in values if values[name] > 1e-9), key=lambda name: (-values[name], name))
    # Where all are the same, none of them stands out.
    if ranked and not (len(ranked) == count and top - min(values.values()) < 1e-9):
        for name in ranked[:3]:
            if values[name] < top / 2:
                break
            left = graph.copy()
            left.remove_node(name)
            parts = len(list(xgi.connected_components(left))) - before + 1
            without = f"Without it, its part would fall into {parts} parts." if before > 1 and parts > 1 else f"Without it, everything would fall into {parts} parts." if parts > 1 else "Without it, there are still other ways."
            start = "holds the most together" if not findings else "holds much together too"
            findings.append(Finding("between", f"“{_names(whole, [name])}” {start}: many of the shortest ways between other things lead through it. {without}", (name,), number=parts))
    findings += _far(whole, graph, xgi)
    return findings


# Say which two things are farthest from each other.
def _far(whole: Whole, graph: Any, xgi: Any) -> list[Finding]:
    biggest = max(xgi.connected_components(graph), key=len)
    # From any thing to the farthest one, and from there again: that is a long way, and in most cases the longest.
    best: tuple[int, Any, Any] = (0, None, None)
    for start in sorted(biggest, key=str) if len(biggest) <= 200 else sorted(biggest, key=str)[:20]:
        ways = {one: length for one, length in xgi.single_source_shortest_path_length(graph, start).items() if length != float("inf")}
        end = max(sorted(ways, key=str), key=lambda one: ways[one])
        best = max(best, (int(ways[end]), start, end), key=lambda one: one[0])
    steps, one, other = best
    if steps < 3:
        return []
    least = "" if len(biggest) <= 200 else "at least "
    return [Finding("far", f"“{_names(whole, [one])}” and “{_names(whole, [other])}” are farthest from each other: {least}{steps} steps.", (one, other), number=steps)]


# Say which things are joined more among themselves than with the rest.
def _close(whole: Whole, edges: dict[str, list[str]], graph: Any, hypernetx: Any, xgi: Any, kumar: Callable) -> list[Finding]:
    count = len(graph.nodes)
    if count > MOST_FOR_GROUPS:
        return [Finding("left out", f"Things that belong closely together were not looked for: that takes too long for {count} things (up to {MOST_FOR_GROUPS}).")]
    # The way to them has some chance in it, and the same question should get the same answer.
    random.seed(0)
    groups = [{str(one) for one in group} for group in kumar(hypernetx.Hypergraph(edges))]
    findings = []
    parts = [set(part) for part in xgi.connected_components(graph)]
    for group in sorted(groups, key=lambda group: (-len(group), min(group))):
        # A whole part was told already, and two things say little.
        if len(group) < 3 or group in parts:
            continue
        findings.append(Finding("close", f"These {len(group)} belong closely together: {_names(whole, sorted(group, key=whole.name_of))}.", tuple(sorted(group)), number=len(group)))
    return findings[:MOST_ALIKE]


# Say which relations join the same things, and which lie completely in another one.
def _repeated(whole: Whole, edges: dict[str, list[str]], graph: Any) -> list[Finding]:
    findings = []
    alike: dict[frozenset, list[str]] = defaultdict(list)
    for name in edges:
        alike[frozenset(edges[name])].append(name)
    for ends, names in alike.items():
        if len(names) > 1 and len(ends) > 1:
            words = ", ".join(f"“{whole.name_of(name)}”" for name in names[:MOST_NAMES])
            findings.append(Finding("same", f"{words} join exactly the same things: {_names(whole, sorted(ends))}.", tuple(sorted(ends)), tuple(names), len(names)))
    findings = findings[:MOST_ALIKE]
    maximal, inside = set(graph.edges.maximal()), []
    for ends, names in alike.items():
        # Of several that say the same one is enough here.
        if len(ends) > 1 and not set(names) & maximal:
            around = min((name for name in maximal if ends < set(edges[name])), key=lambda name: (len(edges[name]), str(name)), default=None)
            if around is not None:
                inside.append(Finding("inside", f"“{whole.name_of(names[0])}” lies completely in “{whole.name_of(around)}”: {_names(whole, sorted(ends))}.", tuple(sorted(ends)), (names[0], around), len(ends)))
    return findings + inside[:MOST_ALIKE]


# Read a hypergraph as text and say the findings as text, for a program that does not want to load the libraries itself.
def run() -> int:
    asked = json.load(sys.stdin)
    whole = Whole.from_record(asked["whole"])
    if asked.get("below"):
        whole = whole.with_below(Path(asked["below"]))
    try:
        findings = analyse_with_code(whole, Path(asked["below"])) if asked.get("below") else analyse(whole)
    except NotPossible as reason:
        json.dump({"problem": str(reason)}, sys.stdout)
        return 1
    json.dump({"findings": [asdict(one) for one in findings], "damaged": whole.damaged}, sys.stdout)
    return 0


# Run when it is started as a program.
if __name__ == "__main__":
    raise SystemExit(run())
