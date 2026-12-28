"""A library in a database, in the real window."""

from hypergraph_library import Edge, Library


# The window goes on when its library moves into a database, sees what others write there, and leads back to text.
def test_database(shell, world):
    Library(world).change(put=[Edge("r1", "relation", "first word", ("fs:alpha.txt", "fs:beta.md"))])
    shell.wait_for(lambda: shell.sees("1 relation"), "the relation")
    Library(world).keep_in("database")
    Library(world).change(put=[Edge("r2", "relation", "second word", ("fs:beta.md", "fs:red.png"))])
    shell.wait_for(lambda: shell.sees("2 relations"), "the relation from the database")
    shell.choose(60, 500, "Keep the relations as text")
    shell.wait_for(lambda: Library(world).path.suffix == ".json", "the text file")
    assert {edge.label for edge in Library(world).edges()} == {"first word", "second word"}
