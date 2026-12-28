"""Scripts and values in the real window."""

import time

from harness import ShellWindow
from test_relations_window import choose

from workspace_shell_dpg.menu import group_command, relate_command
from workspace_shell_dpg.session import CanvasSession


# Say whether a program is still going.
def alive(pid):
    try:
        with open(f"/proc/{pid}/stat") as handle:
            return handle.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


# Find the middle of a card on the canvas as it opens.
def middle(world, name):
    x, y, w, h = CanvasSession(world).scene.bounds(f"fs:{name}")
    return x + w / 2, y + h / 2


# Nothing runs on opening; Run does; closing the window ends the script and what it started.
def test_run_and_close(screen, world):
    (world / "job.sh").write_text("echo $$ >> pids; sleep 300 & echo $! >> pids; wait\n")
    place, shell = middle(world, "job.sh"), ShellWindow(screen, world)
    assert not (world / "pids").exists()
    shell.choose(*place, "Run")
    pids = shell.wait_for(lambda: (world / "pids").exists() and len(lines := (world / "pids").read_text().split()) == 2 and lines, "the script")
    shell.wait_for(lambda: "output" in str(shell.saved()), "the look to be saved")
    assert all(alive(pid) for pid in pids)
    shell.close()
    assert not any(alive(pid) for pid in pids)


# Run every… repeats until Stop, and the output can be read as a list.
def test_repeat_and_stop(screen, world):
    (world / "count.sh").write_text("echo turn; echo x >> .count\n")
    place, shell = middle(world, "count.sh"), ShellWindow(screen, world)
    counted = lambda: len((world / ".count").read_text().split()) if (world / ".count").exists() else 0
    shell.choose(*place, "Run every…")
    shell.wait_for_editor()
    shell.type("1")
    shell.key("Return")
    shell.wait_for(lambda: counted() >= 3, "three runs")
    shell.choose(*place, "Whole output…")
    shell.wait_for(lambda: shell.widget(text="turn"), "the output")
    shell.press("Close")
    shell.choose(*place, "Stop")
    before = counted()
    # Longer than one round, so another run would be seen. One may have started just before Stop.
    time.sleep(2.2)
    assert counted() <= before + 1 and shell.saved_card("count.sh")["every"] == 1
    shell.close()


# The longest menu, that of an unlocked script in a group, stays in the window and can be scrolled to its end.
def test_a_long_menu(screen, world):
    (world / "job.sh").write_text("echo hello\n")
    session = CanvasSession(world)
    session.run(group_command(["fs:job.sh", "fs:alpha.txt"], group_id="g"))
    session.run(relate_command(["fs:job.sh", "fs:alpha.txt"], "explains"))
    session.flush()
    place, shell = middle(world, "job.sh"), ShellWindow(screen, world)
    # The last entry is out of sight at first, both before and after unlocking.
    for last in ("Unlock for changes", "Lock again"):
        shell.click(*place, button=3)
        menu = shell.wait_for(lambda: shell.widget(alias="popup_menu"), "the menu")
        assert menu["min"][1] >= 0 and menu["min"][1] + menu["size"][1] <= 768
        shell._xdo("mousemove", *(round(o + m + 100) for o, m in zip(shell.window_origin(), menu["min"])))
        for _turn in range(15):
            shell._xdo("click", 5)
            time.sleep(0.05)
        shell.press(last)
        shell.wait_for(lambda: not shell.widget(alias="popup_menu"), "the menu to close")
    shell.close()


# Values are typed as lines; a mistake is said and can be corrected.
def test_values(shell):
    choose(shell, (70, 70), (70, 170))
    shell.key("ctrl+g")
    shell.wait_for(lambda: (shell.saved() or {}).get("groups"), "the group")
    shell.choose(60, 35, "Values…")
    shell.wait_for_editor()
    shell.type("PATH = x")
    shell.press("Save")
    shell.wait_for(lambda: shell.sees("is reserved"), "the reason")
    # The dialog is still open, with what was typed.
    field = shell.widget(alias="popup_answer")
    shell._xdo("mousemove", *(round(o + m + 60) for o, m in zip(shell.window_origin(), field["min"])))
    shell._press(1)
    shell.key("ctrl+a")
    shell.type("place = Garden")
    shell.press("Save")
    shell.wait_for(lambda: shell.saved()["groups"][0].get("values") == {"place": "Garden"}, "the values")
