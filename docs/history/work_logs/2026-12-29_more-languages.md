# C, C++, Java, Rust, bash and XML as nested lists (step 55)

Design: `docs/design/slices/2026-12-29-more-languages-design.md`.

**Done:** `more_languages.py` says what a row is in the six languages; the rules for changing, adding and moving are the ones that Python and JavaScript use. Six more packages of the tree-sitter family.

**Decisions:** attributes in Rust move with the row below them. A `.h` file is C++ only when it has classes, templates or namespaces. A bash block that would become empty gets `:`.

**Not covered:** C code with macros that are no C by themselves, such as `PARAMS ((int))` in the source of bash, is only partly understood. Such files open, say at which lines something was not understood, and a change may not add new ones.

**Checks:** about 17,000 real files of this computer were taken apart. More than 100,000 rows got the words that they already had, and every file stayed as it was. About 1,000 random changes to bash scripts were read by bash itself; the errors it found are fixed, and the last run had none.

## Summary

**Step 55 is done: C, C++, Java, Rust, bash and XML files open as nested lists, and their rows can be changed.**

1. Right-click the file → *Open as nested list*.
2. *Enter* changes a row, *Ctrl+Enter* adds one, *Alt+Up/Down* moves it, *Delete* takes it out, *Ctrl+S* saves.
3. Typing the beginning is enough: `if (x)` in C or `for i in 1 2` in bash gets the rest of its block by itself.

A change that would break the file is refused, and the reason is shown.

Next: open one of your C files or bash scripts this way.
