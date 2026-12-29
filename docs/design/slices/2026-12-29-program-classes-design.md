# The structure of C, C++, Java and Rust programs as UML (step 56)

**Goal:** *Show classes as UML* works for files and folders with C, C++, Java and Rust, and the diagram follows the code.

- `program_classes.py` reads types with tree-sitter: structs, unions, enums, classes, interfaces, traits, records. Nothing is compiled or run.
- A type gets its members, who may use them (`+`, `#`, `-`), what it extends, and which types of the project its members have.
- **C and Rust have functions outside of types.** They stand on a card of their own for each file, marked «file», with dashed arrows *uses* to the types that they take or give.
- In Rust the functions of `impl` stand on the card of their type, and `impl Trait for Type` is an arrow *extends*.
- Names are looked up in the same file first, then in the file that lies nearest. The compiler may know better; in projects with several types of the same name an arrow can lead to the wrong one.
- Changing code from the diagram stays with Python. For the others the card leads to the text.
- A folder may hold several languages; its diagram shows all of them.
