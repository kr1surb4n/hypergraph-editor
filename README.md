# Hypergraph Workspace

**Open any folder as an infinite canvas.** Files, notes, commands and code become cards that you can arrange, look into, connect and run. Arranging them never changes your files.

![Four canvases of the demo: film and sound, drawing, relations, commands](docs/pictures/readme/overview.png)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/U7G22AIY7J)

The project has two parts ([both explained](docs/PROJECT.md#the-two-parts-of-the-project)):

- **The editor:** a desktop program, made with Python and Dear PyGui.
- **The library:** `hypergraph_library` keeps what is joined with what. One relation can join more than two things. You can use it without the editor, from Python, the command line or any other language.

## Try it

You need Linux and Python 3.13 or newer.

```bash
./tasks.sh venv                 # once: installs everything into .venv
./tasks.sh demo                 # a project that shows every feature
./tasks.sh run ~/some/folder    # your own folder
```

These programs are not needed, but more works with them: `ffmpeg` for films and sounds, `chromium` or `firefox` to show HTML as a page.

## What it can do

### Files

| | |
|---|---|
| ![Previews of code, Markdown, CSV, SVG, a font and an archive](docs/pictures/readme/files.png) **See what is in a file:** code, Markdown, tables, pictures, PDF, office documents, archives, bytes. | ![A web page, a table, a style sheet and a drawing](docs/pictures/readme/looks.png) **Show it in many ways:** choose the look for each card, or write a command that draws your own. |
| ![A database table](docs/pictures/readme/database.png) **Scroll through whole databases** inside a card. | ![A film and a sound](docs/pictures/readme/film.png) **Play films and sounds** in their cards. |
| ![Notes and text files](docs/pictures/readme/notes.png) **Write** rich notes on the canvas, and edit text files. | ![The code editor](docs/pictures/readme/code.png) **Edit code** with colours and line numbers. |

### Code

| | |
|---|---|
| ![Arrows between the files of Django's forms](docs/pictures/readme/connections.png) **See which file uses which** in Python, C, C++, PHP and JavaScript. | ![A UML diagram of a Rust program](docs/pictures/readme/uml.png) **Show classes as UML** for Python, C, C++, Java and Rust. In Python, changing the diagram changes the code. |
| ![Python as nested blocks](docs/pictures/readme/blocks.png) **Work on code as blocks** that fold and move. | ![A piece of HTML with its style and its script](docs/pictures/readme/pieces.png) **Gather pieces** of several files on one card. |
| ![Sentences about the classes of a program](docs/pictures/readme/analysis.png) **Ask what stands out**, and get the answer in plain words. | ![A cloud of classes in 3D](docs/pictures/readme/space.png) **Fly through everything in 3D.** |

### Connecting and running

| | |
|---|---|
| ![Relations between notes](docs/pictures/readme/relations.png) **Relate anything to anything,** with your own kinds of arrows. | ![A graph of files and notes](docs/pictures/readme/graph.png) **See it as a graph,** a list or a table. |
| ![Commands joined by pipes](docs/pictures/readme/pipes.png) **Run commands on cards** and join them with pipes. | ![Two folders inside portals](docs/pictures/readme/canvases.png) **Look into other folders** through portals. |
| ![Shapes, lines and words](docs/pictures/readme/drawing.png) **Draw** shapes, arrows and lines. | |

## Safe by design

- **Real files are locked.** To rename, move or delete one, you unlock its card first. Deleting means moving to the trash.
- **Nothing runs by itself.** Commands wait for *Run*, also when you open a canvas.
- **Ctrl+Z** takes back what you did on the canvas.
- Everything you arrange is kept in a hidden folder, `.canvas`, next to your files.

## The library

```python
from hypergraph_library import Hypergraph

graph = Hypergraph("my-project")
graph.join("Anna", "gives", "book", "Tom")     # any number of things
for relation in graph.find(about="Tom"):
    print(relation)                            # Anna — gives → book, Tom
```

The editor shows what your program writes. The [tutorial](docs/tutorials/build-your-own-application.md) builds a small application, and [examples](examples) has more.

## Read more

| Read this | To learn |
|---|---|
| [Using it](docs/USING_IT.md) | mouse, keys and menus |
| [The project](docs/PROJECT.md) | what is being built, and why |
| [Features](docs/FEATURES.md) | what exists and what is missing |
| [Where it stands](PROJECT_STATE.md) | what the tests cover, and the known limits |
| [Roadmap](docs/ROADMAP.md) | the whole road, step by step |
| [Pictures from the making](docs/pictures/making/README.md) | 133 pictures, from the first window to the demo |

## Working on it

```bash
./tasks.sh test       # everything; the window tests need Xvfb and xdotool
```

The first attempt is in [archive/first-attempt](archive/first-attempt/README.md). Nothing here depends on it.

## Licence

[MIT](LICENSE): use it, change it and share it, as long as the licence text stays with it.

The code of Django and bash is not part of this project. The demo downloads a few of their files when you press *Run* on their card, together with their licences.
