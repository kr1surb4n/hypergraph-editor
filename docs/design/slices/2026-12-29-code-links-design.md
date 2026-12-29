# How the files of a project are connected (step 52)

**Goal:** open a project in Python, C, C++, PHP or JavaScript, and see which files use which others, without drawing anything by hand.

- *Analyse the relations…* reads the code too. It says which files are used most, which use the most others, which need each other in circles, which are connected to nothing, what comes from outside, and what is asked for but not there.
- Right-click the canvas, *Show how the code is connected*: arrows with the word *uses* between the cards of this canvas. What lies in a folder counts for the card of the folder. Asking again brings the arrows up to date. Ctrl+Z takes them back.
- `hypergraph analyse FOLDER` says the same sentences in a terminal.

**How it is found:** Python by its imports, C and C++ by `#include`, PHP by `require`, `include`, `use` and the names of classes, JavaScript by `import` and `require`. Nothing of the project is run, and nothing in it is changed. It works in another process, so the window goes on.

**Not in it:** which function calls which. Include paths that only the compiler knows are guessed by the end of the path. Folders with the work of others (`vendor`, `node_modules`, `.venv`) are left out.
