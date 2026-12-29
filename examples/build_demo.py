"""Builds the demo project: copies its files, makes the bigger ones, and arranges a canvas for every feature.

    python examples/build_demo.py FOLDER

The folder must not exist yet. Nothing on the canvases is run while building.
"""

import shlex
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from hypergraph_library import Kind
from workspace_shell_dpg import menu
from workspace_shell_dpg.monitors import MONITORS
from workspace_shell_dpg.own_looks import Look
from workspace_shell_dpg.saved_views import SavedView
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.sketches import Sketch

HERE = Path(__file__).resolve().parent

# What a canvas says while its files are not downloaded.
NOT_YET = "**Nothing is here yet.** Go up one folder and run the download card there."


class Canvas:
    # Arrange one folder. Everything goes through the commands of the editor.
    def __init__(self, folder: Path):
        self.session = CanvasSession(folder)

    # Do a command and stop when it does not work.
    def do(self, command) -> str:
        result = self.session.run(command)
        if not result.ok:
            raise SystemExit(f"{self.session.folder.name}: {command.name}: {result.message or self.session.message}")
        return command.payload.get("placement_id") or command.payload.get("group_id")

    # Write a note.
    def note(self, x, y, w, h, text) -> str:
        return self.do(menu.add_note_command(x, y, w=w, h=h, note_text=text))

    # Put a file or folder somewhere, with a look and a size.
    def place(self, name, x, y, w=160.0, h=90.0, look=None, scrolls=False, part=1) -> str:
        card = self.session.scene.find_card(f"fs:{name}")
        if card is None:
            raise SystemExit(f"{self.session.folder.name}: there is no {name}")
        card.x, card.y, card.w, card.h = float(x), float(y), float(w), float(h)
        if look is not None:
            self.do(menu.set_representation_command(card.placement_id, look))
        if scrolls:
            self.do(menu.scroll_command([card.placement_id], True))
        if part > 1:
            self.do(menu.set_part_command(card.placement_id, part))
        return card.placement_id

    # Put a command on the canvas. It waits for Run.
    def command(self, x, y, w, h, words, label="", look=None) -> str:
        command = menu.add_command_command(x, y, words)
        command.payload |= {"w": w, "h": h, **({"label": label} if label else {}), **({"representation_id": look} if look else {})}
        return self.do(command)

    # Draw a shape.
    def draw(self, shape, x, y, w=1.0, h=1.0, color=None, text="", points=(), **style) -> str:
        return self.do(menu.add_drawing_command(x, y, w, h, Sketch(shape, points, **style), color, text))

    # Put an open frame that shows another canvas.
    def window(self, x, y, label, path, zoom=None, w=600.0, h=520.0) -> None:
        view = menu.add_portal_command(x, y, w=w, h=h, label=label, target={"path": path, "kind": "folder_canvas"})
        self.do(menu.set_portal_projection_command(self.do(view), open=True, zoom=zoom))

    # Say how things belong together.
    def relate(self, word, *names) -> str:
        return self.do(menu.relate_command(list(names), word))

    # Show the classes of a file or folder as a diagram.
    def diagram(self, name, x, y) -> None:
        scene = self.session.scene
        if not self.session.show_uml(scene.card_by_id(f"fs:{name}")).ok:
            raise SystemExit(f"{self.session.folder.name}: {name}: {self.session.message}")
        group = next(card for card in scene.cards if card.members is not None)
        left, top, _wide, _high = scene.bounds(group.placement_id)
        self.do(menu.move_command([group.placement_id], x - left, y - top))

    # Put a link to another canvas somewhere.
    def link(self, x, y, path, label, w=200.0, h=70.0) -> str:
        command = menu.add_canvas_link_command(x, y, path, label)
        command.payload |= {"w": w, "h": h}
        return self.do(command)

    # Work until something that goes on in the background is there.
    def wait(self, there, what) -> None:
        end = time.monotonic() + 30
        while not there():
            if time.monotonic() > end:
                raise SystemExit(f"{self.session.folder.name}: {what} did not come: {self.session.message}")
            self.session.tick()
            time.sleep(0.02)

    # Save, and go.
    def __enter__(self):
        return self

    def __exit__(self, *_trouble):
        self.session.close()


# Make a database with two tables that are too long to be seen at once.
def make_database(path: Path) -> None:
    base = sqlite3.connect(path)
    base.execute("create table orders (id integer primary key, customer text, city text, thing text, price real, paid text)")
    base.execute("create table customers (id integer primary key, name text, since int)")
    names, cities, things = ("Ada", "Ben", "Cleo", "Dan", "Eve", "Finn"), ("Lodz", "Oslo", "Lyon", "Porto"), ("apple", "bread", "coffee", "tea", "honey")
    rows = ((names[at % 6], cities[at % 4], things[at * 7 % 5], round(at * 37 % 900 / 10 + 1, 2), "yes" if at % 3 else "no") for at in range(1, 20_001))
    base.executemany("insert into orders (customer, city, thing, price, paid) values (?, ?, ?, ?, ?)", rows)
    base.executemany("insert into customers (name, since) values (?, ?)", ((f"{names[at % 6]} {at}", 2000 + at % 25) for at in range(500)))
    base.commit()
    base.close()


# Make a small film and a tune. Without ffmpeg there are none, and the editor could not play them either.
def make_media(folder: Path) -> bool:
    if shutil.which("ffmpeg") is None:
        return False
    # Every half second another tone.
    tune = "aevalsrc='0.25*sin(2*PI*t*(262+33*mod(floor(t*2)*3,8)))*exp(-3*mod(t,0.5))':d=12"
    make = ["ffmpeg", "-v", "error", "-y"]
    subprocess.run([*make, "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=12", "-f", "lavfi", "-i", tune, "-pix_fmt", "yuv420p", "-shortest", str(folder / "film.mp4")], check=True)
    subprocess.run([*make, "-f", "lavfi", "-i", tune, str(folder / "tune.mp3")], check=True)
    return True


# ---- one canvas after the other ----


def notes_and_files(folder: Path) -> None:
    with Canvas(folder) as canvas:
        about = canvas.note(20, 20, 330, 260, "# Notes and files\n- Drag cards, and pull their lower right corner.\n- **Double-click** a note or a file to write in it.\n- Right-click an empty place: *New text file…*, *New folder…*\n- Right-click a note: *Turn into a text file…*\n- Files are **locked**: unlock one by right-click before you rename, move or delete it.\n- Ctrl+Z takes everything back.")
        poem = canvas.place("poem.txt", 450, 20, 290, 150, "preview")
        shopping = canvas.place("shopping.md", 450, 220, 290, 190, "preview")
        small = canvas.note(770, 20, 220, 110, "Notes know *Markdown*:\n1. one\n2. two\n`code`")
        canvas.do(menu.color_command([small], "#58bcb2"))
        canvas.do(menu.color_command([canvas.note(770, 160, 220, 90, "This one has a colour of its own.")], "#ba92e6"))
        big = canvas.note(20, 440, 330, 100, "Ctrl + makes letters bigger")
        canvas.do(menu.letters_command([big], 2))
        canvas.relate("is about", about, poem)
        canvas.relate("is about", about, shopping)


def looks(folder: Path) -> None:
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 230, "# One file, many looks\nRight-click a file → *Represent as…*\n- *Preview*, *Source text*, *Bytes*, *Properties*\n- *As a page* shows HTML as a browser does.\n- *Open with …* uses the programs of your system.\n- The colour at the left says what kind of file it is.")
        canvas.place("page.html", 350, 20, 330, 330, "rendered")
        canvas.place("style.css", 710, 20, 290, 150, "preview")
        canvas.place("house.svg", 710, 200, 290, 200, "preview")
        canvas.place("planets.csv", 20, 280, 300, 230, "preview")


def database(folder: Path) -> None:
    make_database(folder / "shop.db")
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 270, 230, "# A database\n20,000 orders in a real SQLite file.\n- Turn the wheel over the table, or drag its bars.\n- *PgDn* and *PgUp* go to the other tables.\n- *Scroll its contents* in the menu turns this on and off.")
        canvas.place("shop.db", 320, 20, 640, 480, "preview", scrolls=True, part=2)


def film_and_sound(folder: Path) -> None:
    there = make_media(folder)
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 270, 230, "# Film and sound\n- Click ▶ on a card, or choose it and press **Space**.\n- Click in the long bar to go somewhere, in the short one for the loudness.\n- Nothing plays by itself, and leaving the canvas ends it." + ("" if there else "\n\n**ffmpeg is missing here**, so there is no film."))
        if there:
            canvas.place("film.mp4", 320, 20, 460, 370, "preview")
            canvas.place("tune.mp3", 320, 420, 460, 190, "preview")


def drawing(folder: Path) -> None:
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 290, 290, "# Drawing\nPress **D**. Then a key for the tool:\n- V choose · R rectangle · O ellipse\n- D diamond · L line · A arrow\n- P pen · T text · E eraser\n\nShift makes it straight. Double-click a shape to write in it. Choose several, right-click: *Line up …*. Ctrl+C and Ctrl+V copy.")
        start = canvas.draw("ellipse", 400, 30, 150, 70, "#6ec878", "Start", fill="light")
        ask = canvas.draw("diamond", 375, 170, 200, 120, "#e6d060", "Is it tea?", fill="light")
        yes, no = canvas.draw("rectangle", 350, 390, 130, 70, "#68a0f0", "Drink", fill="full"), canvas.draw("rectangle", 640, 195, 130, 70, "#e85c5c", "Make tea", fill="hatch", rough=True)
        canvas.relate("then", start, ask)
        canvas.relate("yes", ask, yes)
        canvas.relate("no", ask, no)
        canvas.draw("arrow", 705, 60, 1, 120, "#f0a050", points=((0, 0), (0, 1)), line="dashed")
        canvas.draw("text", 640, 20, color="#f0a050", text="This one takes longer")
        canvas.draw("pen", 560, 400, 260, 60, "#ba92e6", points=tuple((at / 40, 0.5 + 0.45 * (-1) ** (at // 5) * (at % 5) / 4) for at in range(41)), width=6.0)
        canvas.draw("line", 560, 490, 260, 1, points=((0, 0), (1, 0)), rough=True)


def relations(folder: Path) -> None:
    with Canvas(folder) as canvas:
        # How arrows with a word look is kept in the folder.
        for kind in (Kind("needs", "solid", "filled", "#68a0f0"), Kind("may use", "dashed", "open", "#e6d060"), Kind("teaches", "thick", "diamond", "#6ec878", ("teacher", "pupil", "subject"))):
            canvas.do(menu.set_kind_command(kind, folder, new=True))
        canvas.note(20, 20, 300, 310, "# Relations and groups\n- Choose cards with Ctrl+click and press **R**: say how they belong together.\n- One relation can join **more than two** things: see *teaches*.\n- Arrows with one word look the same: right-click one, *Kind of arrow…*\n- **G** shows everything as a graph, **L** as a list, **T** as a table, **3** in space, **C** goes back.\n- **V** opens saved views.\n- Ctrl+G makes a group.")
        cake, flour, oven = (canvas.note(x, y, 140, 80, text) for x, y, text in ((370, 30, "Cake"), (370, 230, "Flour"), (600, 30, "Oven")))
        canvas.relate("needs", cake, flour)
        canvas.relate("may use", cake, oven)
        ann, bob, baking = (canvas.note(x, y, 140, 80, text) for x, y, text in ((600, 230, "Ann"), (840, 160, "Bob"), (840, 330, "Baking")))
        relation = canvas.relate("teaches", ann, bob, baking)
        # A relation can be part of another one.
        canvas.relate("began in 2020", relation, canvas.note(600, 400, 140, 80, "Note about it"))
        inside = [canvas.note(x, 450, 130, 80, text) for x, text in ((60, "Plate"), (220, "Fork"))]
        canvas.do(menu.group_command(inside, "On the table"))
        canvas.do(menu.set_view_command(SavedView("Only what is needed", "graph", relations="needs"), folder))
        canvas.do(menu.set_view_command(SavedView("Notes as a table", "table", kinds=("note",)), folder))


def commands(folder: Path) -> None:
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 270, "# Commands and pipes\nNothing here runs by itself. Right-click a card → **Run**.\n- *Run* on the last card of a pipe starts all of it.\n- An arrow with the word **|** carries what one card says to the next.\n- *Run every…* runs a command again and again.\n- The group has a value, `NAME`: the script in it says hello to it. Change it with *Values…*")
        fruit = canvas.command(360, 20, 200, 90, "cat fruit.txt", "Fruit")
        counted = canvas.command(360, 200, 200, 90, "sort | uniq -c | sort -rn", "Count them")
        shown = canvas.command(640, 200, 260, 190, "awk '{print $2 \": \" $1}'", "As bars", "bars")
        canvas.relate("|", fruit, counted)
        canvas.relate("|", counted, shown)
        memory = next(one for one in MONITORS if one.name == "Memory")
        canvas.command(640, 20, 260, 130, memory.command, "Memory", memory.look)
        script = canvas.place("greet.sh", 40, 360, 260, 150, "output")
        group = canvas.do(menu.group_command([script, canvas.note(330, 360, 150, 90, "The value is on the group")], "Greeting"))
        canvas.do(menu.set_values_command(group, {"NAME": "Kasia"}))


def own_looks(folder: Path) -> None:
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 330, "# Looks of your own\nA command gets a file and says what its card shows.\n1. Right-click the table → **Run this look**.\n2. `bars.py` draws it: the table comes in, a picture goes out.\n3. *Change this look…* shows how it is made.\n4. Change a number in `sales.csv`: the picture follows.\n\n*New look…* makes one for any file. It gets the contents, `$FILE` and `$NAME`.")
        sales = canvas.place("sales.csv", 350, 20, 430, 280, "preview")
        canvas.do(menu.look_command(sales, Look("As bars", "python3 bars.py", "*.csv")))
        canvas.relate("draws", canvas.place("bars.py", 350, 360, 430, 190, "preview"), sales)


def code_as_lists(folder: Path) -> None:
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 300, "# Code as a nested list\nRight-click a file → **Open as nested list**.\n- Rows fold, and can be dragged like blocks in Scratch.\n- Double-click a row to change its words.\n- *Ctrl+S* saves, and the rest of the file stays as it was.\n- It works for bash, C, C++, Java, Rust, Python, JavaScript, HTML, XML, CSS, JSON and YAML.")
        for name, x, y in (("backup.sh", 350, 20), ("count.c", 670, 20), ("menu.xml", 350, 300), ("settings.yaml", 670, 300)):
            canvas.place(name, x, y, 290, 250, "preview", scrolls=True)


def programs_as_uml(folder: Path) -> None:
    for name, sources, first in (("shapes-cpp", ("shapes.hpp",), "C++"), ("library-java", (), "Java"), ("zoo-rust", ("main.rs",), "Rust")):
        with Canvas(folder / name) as canvas:
            how = "Made with a right-click on a file → **Show classes as UML**. Press *Fit* to see all of it." if sources else "Every class has its own file here, so their diagram lies **one canvas up**. It was made from the whole folder."
            canvas.note(20, 20, 270, 170, f"# Classes in {first}\n{how}\nDouble-click a class to see its code.")
            files = sorted(one.name for one in (folder / name).iterdir() if one.is_file())
            for at, one in enumerate(files):
                canvas.place(one, 20, 220 + at * 95, 200, 80)
            for source in sources:
                canvas.diagram(source, 320, 20)
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 170, "# Programs as UML\nThree small programs, each on its own canvas with a diagram of its classes. Double-click one.\nIn Python, classes can also be **changed** in the diagram.")
        for at, name in enumerate(("shapes-cpp", "library-java", "zoo-rust")):
            canvas.place(name, 20, 220 + at * 110, 220, 90)
        canvas.diagram("library-java", 360, 20)


# Let the files of a folder be joined as their code says, in rows below a note.
def connected(folder: Path, words: str, columns: int = 4) -> None:
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 420, 190, words)
        # Every second row is moved aside, so that arrows run between the cards.
        cards = [card for card in canvas.session.scene.cards if card.kind in ("file", "folder")]
        for at, card in enumerate(sorted(cards, key=lambda one: one.label.lower())):
            card.x, card.y, card.w, card.h = 20.0 + at % columns * 250 + at // columns % 2 * 60, 260.0 + at // columns * 190, 170.0, 80.0
        canvas.session.show_code()
        canvas.wait(lambda: canvas.session._linking is None, "the connections of the code")
        if not any(card.ends for card in canvas.session.scene.cards):
            raise SystemExit(f"{folder.name}: no connections were found: {canvas.session.message}")


# Say on a canvas that its files are not there yet.
def not_yet(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 110, NOT_YET)


# Take that note away again, because now they are.
def now_there(folder: Path) -> None:
    with Canvas(folder) as canvas:
        gone = [card.placement_id for card in canvas.session.scene.cards if card.note_text == NOT_YET]
        if gone:
            canvas.do(menu.remove_command(gone))


# Put the card on a canvas that downloads a project. Like every command it waits for Run.
def download_card(canvas: Canvas, name: str, words: str, x: float, y: float) -> None:
    script = shlex.quote(str(HERE / "get_sources.py"))
    canvas.command(x, y, 320, 110, f'"${{HYPERGRAPH_PYTHON:-python3}}" {script} {name} .', words)


def django(folder: Path) -> None:
    for name in ("forms", "core"):
        not_yet(folder / "django" / name)
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 320, 270, "# A part of Django\nReal code, to be taken apart. It belongs to others, so you get it yourself:\n1. Right-click the card below → **Run**. It downloads 11 MB.\n2. *Forms* shows how its files are connected.\n3. The frame at the right shows the classes of `paginator.py`.\n4. Go to *Core* and double-click a line of a class: change it, and the code changes too. Ctrl+Z takes it back.")
        download_card(canvas, "django", "Download Django", 20, 310)
        canvas.link(20, 440, "django/forms", "Forms", 150)
        canvas.link(190, 440, "django/core", "Core", 150)
        for at, name in enumerate(("django", "ABOUT.md")):
            canvas.place(name, 20 + at * 170, 530, 150, 80)
        canvas.window(380, 20, "core", "django/core", 0.7)


# Arrange Django's files after they were downloaded.
def django_files(home: Path) -> None:
    for name in ("forms", "core"):
        now_there(home / name)
    connected(home / "forms", "# How Django's forms are connected\nMade with *Show how the code is connected* in the menu of an empty place. An arrow means that a file uses something of another one.\n- **G** shows it as a graph.\n- *Analyse the relations…* says what stands out.")
    with Canvas(home / "core") as canvas:
        for at, name in enumerate(("paginator.py", "validators.py", "__init__.py")):
            canvas.place(name, 20, 20 + at * 110, 180, 80)
        canvas.diagram("paginator.py", 260, 20)
    with Canvas(home) as canvas:
        for at, name in enumerate(("forms", "dispatch", "core", "__init__.py", "LICENSE")):
            canvas.place(name, 20 + at * 190, 20, 170, 80)


def bash(folder: Path) -> None:
    not_yet(folder / "bash")
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 320, 200, "# A part of bash, in C\nThe shell itself. It belongs to others, so you get it yourself:\n1. Right-click the card below → **Run**. It downloads 11 MB.\n2. *Its files* shows how they are connected.")
        download_card(canvas, "bash", "Download bash", 20, 240)
        canvas.link(20, 370, "bash", "Its files", 150)
        canvas.place("ABOUT.md", 190, 370, 150, 80)
        canvas.place("bash", 20, 470, 150, 80)
        canvas.window(380, 20, "bash", "bash", 0.55)


# Arrange the files of bash after they were downloaded.
def bash_files(home: Path) -> None:
    now_there(home)
    connected(home, "# How some files of bash are connected\nThe arrows show which file uses which header, and which functions of another file.\n- Right-click `alias.c` → *Open as nested list*.\n- Right-click `command.h` → *Show classes as UML* shows its structs.")


# What arranges downloaded code.
SOURCE_CANVASES = {"django": django_files, "bash": bash_files}


def hypergraph_command(folder: Path) -> None:
    connected(folder / "shop", "# A very small shop\nThree files that use each other.", 3)
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 330, 330, "# The command `hypergraph`\nEverything that the canvas knows can be asked by programs.\nRight-click a card → **Run**.\n\nIn a terminal, in the folder of the project:\n`./tasks.sh hypergraph analyse demo/13-hypergraph-command/shop`\n\n- *analyse* says how code is connected\n- *find* lists relations\n- *change* writes new ones\n- *pieces* lists the parts of a file")
        canvas.place("shop", 20, 380, 200, 90)
        canvas.command(390, 20, 520, 210, "hypergraph analyse shop", "How is the shop connected?")
        canvas.command(390, 260, 250, 230, "hypergraph pieces shop/basket.py", "What is in basket.py?")
        canvas.command(660, 260, 250, 230, "hypergraph find", "Which relations are here?")
        canvas.relate("sells", canvas.note(20, 500, 140, 80, "Shop"), canvas.note(230, 500, 140, 80, "Coffee"))


def together(folder: Path) -> None:
    with Canvas(folder / "plans") as plans, Canvas(folder / "garden") as garden:
        spring = plans.place("spring.md", 20, 20, 220, 150, "preview")
        beds = garden.place("beds.txt", 20, 20, 220, 120, "preview")
        for canvas in (plans, garden):
            canvas.session.flush()
        ends = [*plans.session.ends_of([spring]), *garden.session.ends_of([beds])]
        plans.do(menu.relate_across_command(ends, "is about"))
    with Canvas(folder) as canvas:
        canvas.note(20, 20, 300, 290, "# Canvases together\n- The two frames are **portals**: they look into other folders. Turn the wheel in one to make it bigger.\n- `spring.md` and `beds.txt` are related, although they lie on different canvases. Go into one: the tag beside it leads to the other.\n- *Relate with something on another canvas…* makes such a relation.\n- *Open in new window* shows both at once.")
        for at, name in enumerate(("plans", "garden")):
            canvas.window(360, 20 + at * 270, name, name, w=420, h=250)
            canvas.place(name, 20 + at * 170, 340, 150, 80)


# The parts of the demo: the folder, what it is called, and what makes it.
PARTS = (
    ("01-notes-and-files", "Notes and files", notes_and_files), ("02-looks", "One file, many looks", looks), ("03-database", "A database", database),
    ("04-film-and-sound", "Film and sound", film_and_sound), ("05-drawing", "Drawing", drawing), ("06-relations", "Relations and groups", relations),
    ("07-commands", "Commands and pipes", commands), ("08-your-own-looks", "Looks of your own", own_looks), ("09-code-as-lists", "Code as nested lists", code_as_lists),
    ("10-programs-as-uml", "C++, Java, Rust as UML", programs_as_uml), ("11-django", "Django", django), ("12-bash-in-c", "bash, in C", bash),
    ("13-hypergraph-command", "hypergraph command", hypergraph_command), ("14-canvases-together", "Canvases together", together),
)  # fmt: skip


# Arrange the canvas from which all others are reached.
def front(folder: Path) -> None:
    with Canvas(folder) as canvas:
        canvas.draw("text", 20, 15, color="#e6d060", text="Hypergraph demo")
        canvas.note(20, 75, 250, 330, "Each card leads to a canvas that shows one thing. **Click** one.\n\n*Up one folder*: click the first name in the row above the canvas.\n\nPlay with everything: this is a copy. `./tasks.sh demo --fresh` makes a new one.\n\nFiles stay locked until you unlock them, and commands wait for *Run*.")
        for at, (name, words, _make) in enumerate(PARTS):
            canvas.link(310 + at % 3 * 235, 75 + at // 3 * 105, name, words)
            # The link stands for the folder, so its own card is not needed here.
            canvas.do(menu.hide_command([f"fs:{name}"]))


# Build everything.
def build(target: Path) -> None:
    if target.exists():
        raise SystemExit(f"{target} is there already")
    shutil.copytree(HERE / "demo", target, ignore=shutil.ignore_patterns("__pycache__", ".canvas"))
    for name, _words, make in PARTS:
        # A part without files of its own has no folder yet.
        (target / name).mkdir(exist_ok=True)
        make(target / name)
    front(target)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    build(Path(sys.argv[1]).resolve())
