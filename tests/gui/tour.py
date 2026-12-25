"""Takes the pictures for docs/USING_IT.md with the real window. Run: ./tasks.sh tour"""

import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

from harness import ShellWindow, VirtualScreen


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
    finally:
        screen.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
