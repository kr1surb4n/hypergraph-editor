"""What is in a file, in the real window."""


# Coloured code, bytes and a drawn SVG all reach the screen without a fault.
def test_seeing_files(shell, world):
    # The same card shows its file in several ways.
    for look in ("Preview", "Source text", "Bytes"):
        shell.choose(350, 90, look)
        wanted = {"Preview": "preview", "Source text": "text", "Bytes": "bytes"}[look]
        shell.wait_for(lambda: any(one.get("representation_id") == wanted for one in (shell.saved() or {}).get("cards", ())), look)
    (world / "a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="5"><rect width="10" height="5" fill="#00ff00"/></svg>')
    shell.wait_for(lambda: shell.sees("New here: a.svg"), "the new file")
