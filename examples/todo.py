"""A to-do list whose tasks can wait for each other.

    python todo.py add "Paint the wall" "Buy paint" "Move the shelf"
    python todo.py next
    python todo.py done "Buy paint"
    python todo.py all
"""

import sys

from hypergraph_library import Hypergraph, NotPossible

graph = Hypergraph(".")


# Say whether a task is done already.
def is_done(task):
    return any(one.names[1] == "done" for one in graph.find(about=task, word="is"))


# Add a task. It waits for all others that are named.
def add(task, *others):
    # What nothing joins is not kept, so even a task that waits for nothing says what it is.
    graph.change(join=[(task, "is a", "task"), *((one, "is a", "task") for one in others), *((task, "waits for", one) for one in others)])


# List the tasks that wait for nothing that is still to do.
def next_tasks():
    tasks = [one.names[0] for one in graph.find(about="task", word="is a")]
    waiting = {one.names[0] for one in graph.find(word="waits for") if not is_done(one.names[1])}
    return [task for task in tasks if task not in waiting and not is_done(task)]


# Do what was asked for.
def main(what="next", *words):
    if what == "add" and words:
        add(*words)
    elif what == "done" and len(words) == 1:
        graph.join(words[0], "is", "done")
    elif what == "all":
        print("\n".join(map(str, graph.find())))
        return
    elif what != "next":
        sys.exit(__doc__)
    print("Next:", ", ".join(next_tasks()) or "nothing, all is done")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except NotPossible as reason:
        sys.exit(f"That does not work: {reason}")
