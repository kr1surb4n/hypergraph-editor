"""The structure of C, C++, Java and Rust programs, and their diagrams."""

import pytest
from test_class_cards import classes, drawn, look
from workspace_shell_dpg.menu import build_context_menu
from workspace_shell_dpg.session import CanvasSession

from hypergraph_library.program_classes import ProgramClasses, ProjectClasses

C = """#include "shop.h"
struct item { int price; char *name; struct item *next; };
typedef struct { struct item *first; int (*sort)(int a); } shop_t;
enum color { RED, GREEN = 2 };
static int count;
static int sum(shop_t *shop, int from) { return 0; }
int main(void) { return 0; }
"""
CPP = """namespace a {
struct Thing { int size; };
class Shop : public Thing, private std::vector<int> {
    Thing secret;
public:
    Shop(int x);
    virtual int sell(const Thing& item) = 0;
    static int all;
protected:
    std::vector<Thing*> things;
    enum Kind { A, B };
};
int Shop::sell(const Thing& item) { return 1; }
}
"""
JAVA = """package a;
public abstract class Shop extends Base implements Seller {
    private Thing first;
    protected static int count = 0;
    public Shop(int x) {}
    public abstract int sell(Thing item);
    enum Kind { BIG, SMALL }
}
interface Seller { int sell(Thing item); }
"""
RUST = """pub struct Shop { pub first: Vec<Thing>, count: i32 }
pub enum Thing { Big, Small(i32) }
trait Seller { fn sell(&self, item: &Thing) -> i32; }
impl Seller for Shop { fn sell(&self, item: &Thing) -> i32 { 1 } }
impl Shop { pub fn new(count: i32) -> Self { todo!() } }
fn main() { }
"""


# Read one file and give its types by name.
def read(folder, name, text, **others):
    (folder / name).write_text(text)
    for other, words in others.items():
        (folder / other.replace("_", ".")).write_text(words)
    return {one.name: one for one in ProgramClasses(folder).of(name)}


# Give the words of some members.
def said(members):
    return [one.text for one in members]


def test_c(tmp_path):
    found = read(tmp_path, "a.c", C)
    assert list(found) == ["item", "shop_t", "color", "a.c"]
    assert found["item"].about == "struct" and said(found["item"].fields) == ["+ price: int", "+ name: char *", "+ next: struct item *"]
    assert found["shop_t"].holds == (("first", "a.c:item"),) and said(found["shop_t"].fields)[1].startswith("+ sort")
    assert found["color"].about == "enum" and said(found["color"].fields) == ["+ RED", "+ GREEN"]
    about = found["a.c"]
    assert about.about == "file" and said(about.fields) == ["- count: int"] and said(about.methods) == ["- sum(shop: shop_t *, from: int): int", "+ main(): int"]
    assert about.uses == ("a.c:shop_t",) and (about.methods[0].line, found["item"].line) == (6, 2)


def test_cpp(tmp_path):
    found = read(tmp_path, "a.cpp", CPP)
    assert set(found) == {"Thing", "Shop", "Shop.Kind"}
    shop = found["Shop"]
    assert shop.extends == ("a.cpp:Thing",) and shop.outside == ("std::vector<int>",) and shop.about == "abstract"
    assert said(shop.fields) == ["- secret: Thing", "+ all: int «static»", "# things: std::vector<Thing*>"]
    assert said(shop.methods) == ["+ Shop(x: int)", "+ sell(item: const Thing&): int «abstract»"]
    assert shop.holds == (("secret", "a.cpp:Thing"), ("things", "a.cpp:Thing")) and said(found["Thing"].fields) == ["+ size: int"]


def test_java(tmp_path):
    found = read(tmp_path, "Shop.java", JAVA, Base_java="class Base {}\n", Thing_java="class Thing {}\n")
    assert set(found) == {"Shop", "Shop.Kind", "Seller"}
    shop = found["Shop"]
    assert shop.about == "abstract" and shop.extends == ("Base.java:Base", "Shop.java:Seller") and shop.holds == (("first", "Thing.java:Thing"),)
    assert said(shop.fields) == ["- first: Thing", "# count: int «static»"] and said(shop.methods) == ["+ Shop(x: int)", "+ sell(item: Thing): int «abstract»"]
    assert found["Seller"].about == "interface" and said(found["Seller"].methods) == ["+ sell(item: Thing): int"] and said(found["Shop.Kind"].fields) == ["+ BIG", "+ SMALL"]


def test_rust(tmp_path):
    found = read(tmp_path, "a.rs", RUST)
    assert list(found) == ["Shop", "Thing", "Seller", "a.rs"]
    shop = found["Shop"]
    assert shop.extends == ("a.rs:Seller",) and shop.holds == (("first", "a.rs:Thing"),) and said(shop.fields) == ["+ first: Vec<Thing>", "- count: i32"]
    assert said(shop.methods) == ["+ sell(item: &Thing): i32", "+ new(count: i32): Self «static»"]
    assert found["Thing"].about == "enum" and found["Seller"].about == "trait" and said(found["a.rs"].methods) == ["- main()"]


# Types are found in other files, the nearest one first; broken and strange files stop nothing.
def test_many_files(tmp_path):
    for name, text in {"near/a.h": "struct thing { int a; };\n", "far/a.h": "struct thing { int b; };\n", "near/a.c": "struct box { struct thing one; };\n", "bad.c": "struct {{{ ( int\n", "bad.rs": "\x00\xff"}.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    known = ProgramClasses(tmp_path)
    assert known.of("near/a.c")[0].holds == (("one", "near/a.h:thing"),)
    assert {one.id for one in known.of("near")} == {"near/a.h:thing", "near/a.c:box"} and len(known.of(".")) >= 3
    assert not known.news()
    (tmp_path / "near/a.h").write_text("struct thing { int a, c; };\n")
    assert known.news() and not known.news() and len(known.of("near/a.h")[0].fields) == 2


# A folder shows the classes of all its languages.
def test_all_languages(tmp_path):
    (tmp_path / "a.py").write_text("class A: ...\n")
    (tmp_path / "a.rs").write_text("struct B;\n")
    known = ProjectClasses(tmp_path)
    assert [one.id for one in known.of(".")] == ["a.py:A", "a.rs:B"] and [one.id for one in known.of("a.py")] == ["a.py:A"]
    version = known.version
    (tmp_path / "a.rs").write_text("struct C;  \n")
    assert known.news() and known.version > version and [one.name for one in known.of(".")] == ["A", "C"]
    assert [one.id for one in known.python.of(".")] == ["a.py:A"]


@pytest.fixture
def session(tmp_path):
    (tmp_path / "a.c").write_text(C)
    session = CanvasSession(tmp_path)
    assert session.show_uml(session.scene.find_card("fs:a.c")).ok
    yield session
    session.close()


# The diagram shows the types with arrows, follows the code, and offers only what works for C.
def test_diagram(session, tmp_path):
    cards = classes(session)
    assert set(cards) == {"item", "shop_t", "color", "a.c"} and "+ price: int" in drawn(session)
    arrows = {card.label: card.ends for card in session.scene.everything() if card.ends is not None}
    assert arrows["first"] == (cards["shop_t"].placement_id, cards["item"].placement_id) and arrows["uses"] == (cards["a.c"].placement_id, cards["shop_t"].placement_id)
    (tmp_path / "a.c").write_text(C.replace("int price", "long price"))
    assert look(session) and "+ price: long" in drawn(session)
    ids = {item.id for section in build_context_menu(cards["item"], session.registry).sections for item in section.items}
    assert "edit_class" in ids and not ids & {"add_attribute", "rename_class", "delete_class"}


# Files without types say so.
def test_nothing_to_show(tmp_path):
    (tmp_path / "a.h").write_text("#define A 1\n")
    session = CanvasSession(tmp_path)
    assert not session.show_uml(session.scene.find_card("fs:a.h")).ok and "no classes" in session.message
    session.close()


# What the standard library has is not taken for a type of the project with the same name.
def test_standard_names(tmp_path):
    found = read(tmp_path, "a.cpp", "struct string {};\nstruct Shop { std::string name; string other; operator bool() const; union { int a; string b; } both; void (*run)(int); };\n")
    assert found["Shop"].holds == (("other", "a.cpp:string"), ("both", "a.cpp:string"))
    assert said(found["Shop"].fields) == ["+ name: std::string", "+ other: string", "+ both: union {…}", "+ run: void (*)(…)"]
