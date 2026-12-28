import io

import pytest

from stepinto import cli
from stepinto.settings import key_file


def test_missing_key_explains_what_to_do(monkeypatch, capsys):
    monkeypatch.setattr(cli, "find_api_key", lambda: None)
    assert cli.main([]) == 1
    shown = capsys.readouterr().out
    assert "aistudio.google.com/apikey" in shown
    assert key_file().exists()


def test_folder_that_does_not_exist(capsys, tmp_path):
    assert cli.main([str(tmp_path / "nope")]) == 2
    assert "isn't a folder" in capsys.readouterr().out.replace("\n", " ")


def test_version(capsys):
    with pytest.raises(SystemExit) as stopped:
        cli.main(["--version"])
    assert stopped.value.code == 0
    assert "stepinto 0.1.0" in capsys.readouterr().out


def test_opens_a_folder_and_leaves(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "find_api_key", lambda: "fake-key")
    monkeypatch.setattr("sys.stdin", io.StringIO("/exit\n"))
    assert cli.main([str(tmp_path)]) == 0
    assert "Understand code one step at a time" in capsys.readouterr().out
