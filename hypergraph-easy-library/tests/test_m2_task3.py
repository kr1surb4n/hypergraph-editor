import uuid, tempfile
from pathlib import Path
from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import save, load

def test_m2_task3_save_load_roundtrip():
    """M2 Task 3: save and load preserve element positions."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "test_folder"
        folder.mkdir()

        # Build canvas from folder (creates elements from directory listings)
        c = Canvas.build(folder)

        # Modify element positions (simulate drag)
        for eid, el in c.elements.items():
            el.presentation.x = 42.0
            el.presentation.y = 99.0
            break  # one change is sufficient

        # Save to folder's .canvas/ sidecar
        save(c)

        # Load back from folder
        c_loaded = load(folder)

        # Verify positions survived roundtrip
        for eid, el in c_loaded.elements.items():
            if eid == list(c.elements)[0]:
                assert el.presentation.x == 42.0, f"x preserved: {el.presentation.x}"
                assert el.presentation.y == 99.0, f"y preserved: {el.presentation.y}"
                break