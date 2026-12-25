"""How the canvas folder is chosen: CLI argument, then PROJECT_FOLDER, then .env, then cwd."""

from workspace_shell_dpg.entry import resolve_folder


# the CLI argument wins over everything.
def test_cli_argument_wins(tmp_path, monkeypatch):
    here = tmp_path / "here"; here.mkdir()
    assert resolve_folder(str(tmp_path / "chosen"), {"PROJECT_FOLDER": str(here)}, here) == tmp_path / "chosen"


# PROJECT_FOLDER is used when the CLI is empty.
def test_env_var_second(tmp_path):
    here = tmp_path / "here"; here.mkdir()
    assert resolve_folder(None, {"PROJECT_FOLDER": str(tmp_path / "env")}, here) == tmp_path / "env"


# a .env file in cwd is third, and tolerates quotes, comments and blanks.
def test_dotenv_third(tmp_path):
    (tmp_path / ".env").write_text('# comment\nPROJECT_FOLDER="%s"\n\n' % (tmp_path / "dotenv"))
    assert resolve_folder(None, {}, tmp_path) == tmp_path / "dotenv"


# with nothing given, the working directory is the canvas.
def test_cwd_last(tmp_path):
    assert resolve_folder(None, {}, tmp_path) == tmp_path
