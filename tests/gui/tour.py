"""Takes the pictures for docs/USING_IT.md with the real window. Run: ./tasks.sh tour"""

import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

from harness import ShellWindow, VirtualScreen
from workspace_core.commands import Command, CommandScope
from workspace_shell_dpg.menu import (
    add_link_command,
    add_note_command,
    add_portal_command,
    group_command,
    move_command,
    relate_command,
    set_portal_projection_command,
    set_values_command,
)
from workspace_shell_dpg.session import CanvasSession


# Build a small folder that looks like somebody's project.
def _build_garden(folder: Path) -> None:
    (folder / "seeds" / ".canvas").mkdir(parents=True)
    (folder / "plan.md").write_text("# Garden plan\n\n1. Dig two beds\n2. Tomatoes by the south wall\n3. Water in the evening\n")
    (folder / "water.py").write_text('def water(bed, litres):\n    for plant in bed:\n        plant.drink(litres)\n')
    # Paint a small sunset, so there is a picture to look at.
    sky = Image.new("RGB", (160, 100))
    sky.putdata([(250 - y, 120 + x // 3, 60 + y) for y in range(100) for x in range(160)])
    sky.save(folder / "sunset.png")
    (folder / "seeds" / "beans.txt").write_text("Sow after the last frost.\n")
    note = {"placement_id": "idea", "x": 50, "y": 180, "w": 220, "h": 100, "label": "Idea", "kind": "note"}
    note |= {"representation_id": "virtual_note", "note_text": "Beans climb. Put them next to the fence."}
    (folder / "seeds" / ".canvas" / "shell_canvas.json").write_text(json.dumps({"version": 4, "cards": [note]}))


# Lay out a garden with relations, two of its ends living in the folder below.
def _relate_garden(folder: Path) -> None:
    session = CanvasSession(folder)
    below = (folder / "seeds").resolve()
    for name, dx, dy in (("fs:seeds", 220, 0), ("fs:water.py", 220, 60), ("fs:sunset.png", 190, 70)):
        session.run(move_command([name], dx, dy))
    for name, x in (("fs:beans.txt", 50), ("idea", 420)):
        session.run(add_link_command(session.canvas_of(below).card_by_id(name), "seeds", name, x, 420))
    links = [card.placement_id for card in session.scene.cards if card.proxy is not None]
    session.run(add_portal_command(680, 50, w=300, h=470, placement_id="p", label="seeds", target={"path": "seeds", "kind": "folder_canvas"}))
    session.run(set_portal_projection_command("p", open=True, pan_x=0.0, pan_y=-60.0, zoom=1.0))
    session.run(relate_command(["fs:water.py", "fs:plan.md"], "implements"))
    session.run(relate_command(["fs:plan.md", "fs:sunset.png", links[0]], "needs"))
    session.run(relate_command(links, "explains"))
    session.flush()


# Walk through the main features and take a picture of each.
def main(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    screen = VirtualScreen()
    try:
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place) / "garden"
            _build_garden(folder)
            shell = ShellWindow(screen, folder)
            # Keep only the window itself, without the empty screen around it.
            ox, oy = shell.window_origin()

            # Save one picture of the window.
            def snap(name: str) -> None:
                shell.move(980, 660)
                shell.picture().crop((ox, oy, ox + 1024, oy + 768)).convert("P", palette=Image.Palette.ADAPTIVE).save(target / name)

            # In name order: plan.md, seeds / sunset.png, water.py.
            shell.choose(60, 60, "Preview")
            shell.choose(60, 160, "Image")
            shell.choose(280, 160, "Preview")
            snap("1-cards.png")
            shell.choose(280, 60, "Open as portal")
            portal = shell.wait_for(lambda: (shell.saved() or {}).get("portals"), "the portal")[0]
            shell.choose(portal["x"] + 8 + 150 * 0.6, portal["y"] + 28 + 230 * 0.6, "Use on this canvas")
            shell.wait_for(lambda: shell.saved()["proxies"], "the link")
            shell.key("Home")
            snap("2-portal-and-link.png")
            link = shell.on_screen(shell.saved()["proxies"][0])
            shell.click(link[0] - 60, link[1], button=3)
            shell.wait_for(lambda: shell.widget(text="Make a real copy"), "the menu")
            snap("3-link-menu.png")
            shell.key("Escape")
            # Choose two cards and put them in a group.
            shell._xdo("keydown", "ctrl")
            for name in ("plan.md", "seeds"):
                shell.click(*shell.on_screen(shell.saved_card(name)))
            shell._xdo("keyup", "ctrl")
            shell.key("ctrl+g")
            shell.wait_for(lambda: shell.saved().get("groups"), "the group")
            snap("4-group.png")
            shell.close()
            # A second garden shows relations, here and in the folder below.
            folder = Path(place) / "project"
            _build_garden(folder)
            # Leave room between the two things below, so the arrow can be seen.
            path = folder / "seeds" / ".canvas" / "shell_canvas.json"
            path.write_text(path.read_text().replace('"y": 180', '"y": 380'))
            beans = CanvasSession(folder / "seeds")
            beans.run(move_command(["fs:beans.txt"], 0, 100 - beans.scene.card_by_id("fs:beans.txt").y))
            beans.flush()
            _relate_garden(folder)
            shell = ShellWindow(screen, folder)
            snap("5-relations.png")
            # The same relations once more, as a graph.
            shell.key("g")
            shell.wait_for(lambda: shell.sees("Graph ·"), "the graph")
            snap("6-graph.png")
            # And as a list and a table.
            for key, name in (("l", "List"), ("t", "Table")):
                shell.key(key)
                shell.wait_for(lambda: shell.sees(f"{name} ·"), "the rows")
                snap(f"{'7' if key == 'l' else '8'}-{name.lower()}.png")
            shell.close()
            # A group with values, a note that uses them and a script that shows what it said.
            folder = Path(place) / "greenhouse"
            folder.mkdir()
            (folder / "weather.sh").write_text('echo "$place: 21 °C, dry"\necho "Water the $plant today"\n')
            session = CanvasSession(folder)
            session.run(Command("resize_placement", CommandScope.VIEW_LOCAL, True, payload={"placement_id": "fs:weather.sh", "w": 300, "h": 170}))
            session.run(add_note_command(400, 50, placement_id="n", w=300, h=130, note_text="Today in the ${place}:\nlook after the ${plant}."))
            session.run(group_command(["fs:weather.sh", "n"], label="South side", group_id="g"))
            session.run(set_values_command("g", {"place": "Greenhouse", "plant": "tomatoes"}))
            session.flush()
            shell = ShellWindow(screen, folder)
            shell.choose(120, 100, "Run")
            shell.wait_for(lambda: shell.saved_card("weather.sh")["representation_id"] == "output", "the output")
            shell.key("Escape")
            snap("9-live-card.png")
            shell.close()
    finally:
        screen.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
