"""A group becomes a real folder in the real window: locked first, then on purpose, then back again."""

from harness import ShellWindow
from workspace_shell_dpg.menu import add_note_command, group_command
from workspace_shell_dpg.session import CanvasSession


# The whole road: the lock says no, unlocking helps, a taken name keeps the dialog open, Ctrl+Z takes all back.
def test_from_group_to_folder(screen, world):
    session = CanvasSession(world)
    session.run(add_note_command(400, 500, placement_id="n", w=220, h=130, note_text="Buy seeds"))
    session.run(group_command(["fs:alpha.txt", "n"], group_id="g", label="Garden"))
    session.flush()
    card, (x, y, _w, _h) = session.scene.card_by_id("fs:alpha.txt"), session.scene.bounds("g")
    shell = ShellWindow(screen, world)
    frame, file = (x + 30, y + 10), (card.x + 30, card.y + 30)
    shell.choose(*frame, "Turn into a folder…")
    shell.wait_for(lambda: shell.sees("Real files in this group are locked"), "the reason")
    assert not (world / "Garden").exists()
    shell.choose(*file, "Unlock for changes")
    shell.choose(*frame, "Turn into a folder…")
    shell.wait_for_editor()
    shell.key("ctrl+a")
    shell.type("other")
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("There is already something called"), "the mistake")
    shell.key("ctrl+a")
    shell.type("Plot")
    shell.press("Make folder")
    shell.wait_for(lambda: (world / "Plot" / "alpha.txt").exists(), "the file in the folder")
    assert (world / "Plot" / "Buy seeds.md").read_text() == "Buy seeds\n" and not (world / "alpha.txt").exists()
    shell.key("ctrl+z")
    shell.wait_for(lambda: (world / "alpha.txt").exists() and not (world / "Plot").exists(), "everything to come back")
    shell.close()
