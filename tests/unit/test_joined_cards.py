"""Tests, fixtures and documents beside the code they belong to."""

import pytest
from test_class_cards import classes, look
from workspace_shell_dpg.menu import build_context_menu, remove_command
from workspace_shell_dpg.piece_cards import name_of, places_of
from workspace_shell_dpg.session import CanvasSession

CODE = "class Shop:\n    def sell(self): ...\n\n\ndef lonely(): ...\n"
TEST = "from shop import Shop\n\n\ndef test_one():\n    Shop()\n\n\ndef test_two(shop):\n    shop.sell()\n"
FIXTURE = "import pytest\nfrom shop import Shop\n\n\n@pytest.fixture\ndef shop():\n    return Shop()\n"
WORDS = "# About\n\nA `Shop` sells.\n\nMore words.\n"


# Open a folder with code, its tests and a document.
@pytest.fixture
def session(tmp_path):
    for name, text in {"shop.py": CODE, "test_shop.py": TEST, "conftest.py": FIXTURE, "words.md": WORDS}.items():
        (tmp_path / name).write_text(text)
    session = CanvasSession(tmp_path)
    yield session
    session.close()


# Give the pieces that were brought, by the names of their files.
def brought(session):
    return {places_of(card)[0].file: [name_of(place) for place in places_of(card)] for card in session.scene.cards if card.kind == "pieces"}


# List the arrows as (word, from, to).
def arrows(session):
    label = lambda name: session.scene.card_by_id(name).label
    return sorted((card.label, label(card.ends[0]), label(card.ends[1])) for card in session.scene.everything() if card.ends is not None)


# One entry brings all that belongs to a file, in one step, and says what nobody tests.
def test_file(session):
    card = session.scene.find_card("fs:shop.py")
    entries = {item.id for section in build_context_menu(card, session.registry).sections for item in section.items}
    assert "show_joined" in entries
    assert session.show_joined(card).ok
    assert brought(session) == {"test_shop.py": ["test_one", "test_two"], "conftest.py": ["shop"], "words.md": ["A `Shop` sells."]}
    assert [word for word, _one, _other in arrows(session)] == ["describes", "sets up", "tests"]
    assert {other for _word, _one, other in arrows(session)} == {"shop.py"}
    assert "lonely" in session.message
    assert session.undo().ok and not brought(session) and not arrows(session)


# A class in a diagram has its own, and asking again brings only what is new.
def test_class_again(session, tmp_path):
    session.show_uml(session.scene.find_card("fs:shop.py"))
    card = classes(session)["Shop"]
    assert session.show_joined(card).ok
    before = len(session.scene.cards)
    assert not session.show_joined(card).ok and "here already" in session.message
    (tmp_path / "test_shop.py").write_text(TEST + "\n\ndef test_three():\n    Shop()\n")
    look(session)
    assert session.show_joined(card).ok and len(session.scene.cards) == before
    assert brought(session)["test_shop.py"] == ["test_one", "test_two", "test_three"]


# An arrow stays only while the words say it, and comes back with them. It is never saved.
def test_arrows_follow(session, tmp_path):
    session.show_joined(session.scene.find_card("fs:shop.py"))
    (tmp_path / "words.md").write_text(WORDS.replace("`Shop`", "Somebody"))
    look(session)
    assert [word for word, _one, _other in arrows(session)] == ["sets up", "tests"]
    (tmp_path / "words.md").write_text(WORDS)
    look(session)
    assert len(arrows(session)) == 3
    session.flush()
    again = CanvasSession(tmp_path)
    assert len(arrows(again)) == 3 and not any("describes" in path.read_text() for path in (tmp_path / ".canvas").glob("*.json"))
    again.close()


# The arrows cannot be taken away alone; taking the card away takes them along.
def test_remove(session):
    session.show_joined(session.scene.find_card("fs:shop.py"))
    arrow = next(card for card in session.scene.everything() if card.label == "tests")
    assert not session.run(remove_command([arrow.placement_id])).ok and "test_shop.py" in session.message
    assert session.run(remove_command([arrow.ends[0]])).ok and "tests" not in [word for word, _one, _other in arrows(session)]


# Code that nothing speaks of says so.
def test_nothing(session, tmp_path):
    (tmp_path / "alone.py").write_text("def alone(): ...\n")
    session.reload()
    assert not session.show_joined(session.scene.find_card("fs:alone.py")).ok and "No test" in session.message


# In a folder without any tests nobody has to hear that nothing is tested.
def test_no_tests_at_all(session, tmp_path):
    (tmp_path / "test_shop.py").unlink()
    look(session)
    assert session.show_joined(session.scene.find_card("fs:shop.py")).ok and "no test" not in session.message
