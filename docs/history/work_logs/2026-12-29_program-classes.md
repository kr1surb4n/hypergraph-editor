# C, C++, Java and Rust programs as UML (step 56)

Design: `docs/design/slices/2026-12-29-program-classes-design.md`.

**Done:** `program_classes.py` reads the types with tree-sitter. The diagrams of the editor take the classes of all languages from one place, `ProjectClasses`.

**Decisions:** names are looked up in the same file, then in the nearest one; there is no compiler behind it. With several types of the same name an arrow may lead to the wrong one. A diagram shows at most 150 classes, as before, so a big project is best shown folder by folder.

**Checks:** the sources of bash (392 files, 1 second), fmt and the system headers for C and C++ were read, and what looked strange was corrected or cut. No Java or Rust project was at hand, so those two are tested with small files only. About 160,000 files with random damage stopped nothing.

## Summary

**Step 56 is done: C, C++, Java and Rust programs can be shown as UML.**

Right-click a file or a folder → *Show classes as UML*.

- Structs, enums, classes, interfaces and traits get a card with their members.
- Arrows show what extends what, and which type is used in which.
- The functions of a C or Rust file stand on a card of their own, marked «file».
- The diagram follows the code. A double-click on a card opens its code.

Changing the code from the diagram works for Python only.

Next: right-click one of your C files and choose *Show classes as UML*.
