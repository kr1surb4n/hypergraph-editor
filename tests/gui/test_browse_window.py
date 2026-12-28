"""The file browser behind the Browse button, in the real window."""

import time

# Where the file browser draws its parts on the private screen; they are not widgets, so they cannot be asked.
FIRST_FOLDER = (225, 316)
OK = (183, 745)
CANCEL = (233, 745)


# Open the question for a folder and go to the file browser from there.
def browse(shell):
    shell.key("ctrl+o")
    shell.wait_for_editor()
    shell.press("Browse")
    # The browser needs a moment to read the folder.
    time.sleep(0.5)


# Click a place on the private screen.
def click(shell, place):
    shell._xdo("mousemove", *place)
    time.sleep(0.12)
    shell._press(1)
    time.sleep(0.2)


# Read what stands in the question's text field, or None while it is not on screen.
def answer(shell):
    return (shell.widget(alias="popup_answer") or {}).get("text")


# A click in the file browser chooses a folder, OK brings it into the question, and Enter goes there.
def test_browse_to_a_folder(shell, world):
    browse(shell)
    click(shell, FIRST_FOLDER)
    click(shell, OK)
    shell.wait_for(lambda: answer(shell) == str(world / "other"), "the chosen folder in the question")
    # The toolbar has a button Open too, so the question is answered with Enter.
    shell.wait_for_editor()
    shell.key("Return")
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("inner.txt   (file)"), "the other folder")


# Cancel in the file browser goes back to the question, with its words and the keyboard.
def test_cancel_browsing(shell, world):
    browse(shell)
    click(shell, CANCEL)
    shell.wait_for_editor()
    assert answer(shell) == str(world)
    # The question still works: a path typed now is opened with Enter.
    shell.key("ctrl+a")
    shell.type("other")
    shell.key("Return")
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("inner.txt   (file)"), "the other folder")


# OK without choosing anything means the folder that is shown. Escape closes everything.
def test_ok_at_once_and_escape(shell, world):
    browse(shell)
    click(shell, OK)
    shell.wait_for(lambda: answer(shell) == str(world), "the shown folder in the question")
    shell.press("Browse")
    time.sleep(0.5)
    shell.key("Escape")
    # The canvas has the keyboard again, so its own keys work.
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("alpha.txt   (file)"), "the canvas to listen again")


# A double-click goes into a folder, and OK takes the folder that is shown then.
def test_go_into_a_folder(shell, world):
    (world / "other" / "deep").mkdir()
    browse(shell)
    shell._xdo("mousemove", *FIRST_FOLDER)
    time.sleep(0.12)
    shell._xdo("click", "--repeat", 2, "--delay", 90, 1)
    time.sleep(0.5)
    # Now the first folder in the list is the one inside.
    click(shell, FIRST_FOLDER)
    click(shell, OK)
    shell.wait_for(lambda: answer(shell) == str(world / "other" / "deep"), "the inner folder in the question")


# A portal's target is written as seen from this folder.
def test_browse_for_a_portal(shell):
    shell.choose(500, 400, "Add portal placeholder")
    shell.wait_for(lambda: (shell.saved() or {}).get("portals"), "the portal")
    shell.choose(520, 420, "Set target…")
    shell.wait_for_editor()
    shell.press("Browse")
    time.sleep(0.5)
    click(shell, FIRST_FOLDER)
    click(shell, OK)
    shell.wait_for(lambda: answer(shell) == "other", "the target")
    shell.press("Save")
    shell.wait_for(lambda: shell.saved()["portals"][0]["portal"]["target"].get("path") == "other", "the saved target")
