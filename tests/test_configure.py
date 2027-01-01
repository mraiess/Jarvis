import os
import sys
import warnings
from getpass import GetPassWarning

import pytest
from jarvis import configure


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in set.union(*configure.FIELDS.values()):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)


@pytest.mark.parametrize("provider", ["gemini", "telegram"])
def test_setup_is_private_and_never_overwrites(provider, monkeypatch, tmp_path, capsys):
    model = "gemini-3.5-flash-lite"
    value = "x" * 32 if provider == "gemini" else "12345:" + "x" * 32
    answers = iter([value] if provider == "gemini" else ["101", value])
    monkeypatch.setattr(configure, "getpass", lambda _: next(answers))
    monkeypatch.setattr("builtins.input", lambda _: model)
    monkeypatch.setattr(sys, "argv", ["configure", provider])
    configure.main()
    path = tmp_path / (".env." + provider)
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(SystemExit, match="Keeping"):
        configure.main()
    configure.load_private(provider)
    var = "GEMINI_API_KEY" if provider == "gemini" else "TELEGRAM_BOT_TOKEN"
    assert os.getenv(var) == value
    monkeypatch.setenv(var, "override")
    configure.load_private(provider)
    assert os.getenv(var) == "override"
    out, err = capsys.readouterr()
    assert value not in out + err


@pytest.mark.parametrize("case", ["wrong_mode", "link", "unexpected", "large", "directory"])
def test_bad_secret_file_is_refused(case, tmp_path):
    key = "GEMINI_API_KEY"
    path = tmp_path / ".env.gemini"
    if case == "link":
        target = tmp_path / "target"
        target.write_text("GEMINI_API_KEY=test")
        target.chmod(0o600)
        path.symlink_to(target)
    elif case == "directory":
        path.mkdir()
    else:
        path.write_text(
            "GEMINI_API_KEY=test\n"
            + {"large": "x" * 8200, "unexpected": "JARVIS_DB=bad"}.get(case, "")
        )
        path.chmod(0o644 if case == "wrong_mode" else 0o600)
    with pytest.raises(SystemExit, match="No connection"):
        configure.load_private("gemini")
    assert key not in os.environ


def test_abort_if_echo_cannot_be_disabled(tmp_path, monkeypatch):
    def unsafe(_):
        warnings.warn("Cannot disable echo", GetPassWarning)
        pytest.fail("Did not stop before secret entry")

    monkeypatch.setattr(configure, "getpass", unsafe)
    monkeypatch.setattr(sys, "argv", ["configure", "telegram"])
    with pytest.raises(SystemExit, match="terminal"):
        configure.main()
    assert not (tmp_path / ".env.telegram").exists()
