# Nested lists for C, C++, Java, Rust, bash and XML (step 55)

**Goal:** *Open as nested list* works for these files, and rows can be changed, added, moved and taken out as in HTML and Python.

- The grammars are packages of the same family as those in use: tree-sitter-c, -cpp, -java, -rust, -bash, -xml.
- `more_languages.py` says what a row is in each of them. It also says where the first line of a block ends and where its inside is, so the rules for moving and adding rows stay one for all.
- **XML** follows HTML, without elements that hold nothing. A file that could be read before a change can be read after it.
- **C, C++, Java, Rust** follow JavaScript. Typing the beginning is enough: `if (x)`, `int f(int a)`, `struct S`. Lists with commas (values of an enum, fields in Rust, arms of `match`) get their commas.
- **bash** has blocks from `then` to `fi` and from `do` to `done`. A block that would become empty gets `:`, as Python gets `pass`.
- A `.h` file is read as C++ when it has classes, templates or namespaces, otherwise as C.
- Attributes in Rust (`#[derive(…)]`) belong to the row below them, as comments do.

**Checked with:** the source of bash, fmt, and the XML and shell files of this computer. Changing a row to the words that it has must leave every file as it is.
