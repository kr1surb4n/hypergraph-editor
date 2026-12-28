"""A link to another canvas in the real window."""


# Make a link by typing, double-click it by habit, come back, and find it there.
def test_make_and_follow(shell):
    shell.choose(500, 400, "Add canvas link…")
    shell.wait_for_editor()
    # A folder that does not exist is said at once.
    shell.type("nowhere")
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("Folder not found"), "the mistake to be named")
    shell.key("ctrl+a")
    shell.type("other")
    shell.key("Return")
    record = shell.wait_for(lambda: ((shell.saved() or {}).get("portals") or [None])[0], "the link")
    assert (record["label"], record["representation_id"]) == ("other", "canvas_link")
    shell.double_click(520, 420)
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("inner.txt   (file)"), "the other canvas")
    shell.key("Escape")
    # The trail leads back.
    shell.press("world")
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("alpha.txt   (file)"), "the first canvas")
