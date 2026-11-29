"""Start/build scripts and requirement files (text checks, no Windows needed)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_desktop_shortcut_starts_pythonw_without_console() -> None:
    bat = _text("Start Ihatechess.bat")
    lines = bat.splitlines()
    shortcut = lines[lines.index(":make_shortcut") + 1]
    assert "$s.TargetPath='%VENV_PYW%'" in shortcut and "$s.Arguments='-m chessvision'" in shortcut
    assert "$s.WorkingDirectory='%~dp0'" in shortcut and "Start Ihatechess.bat" not in shortcut
    assert 'set "VENV_PYW=%~dp0.venv\\Scripts\\pythonw.exe"' in bat
    assert bat.index('set "ICON=') < bat.index("call :make_shortcut")  # icon known before the shortcut


def test_start_scripts_install_pinned_requirements_first() -> None:
    for name in ("Start Ihatechess.bat", "Start Ihatechess.command", "start-ihatechess.sh"):
        s = _text(name)
        assert s.index("requirements.txt") < s.index("--no-deps"), name
        assert all("--no-deps" in line for line in s.splitlines() if "pip install" in line and " -e " in line), name


def test_dev_requirements_are_split() -> None:
    runtime, dev = _text("requirements.txt"), _text("requirements-dev.txt")
    assert "pytest" not in runtime
    assert "-r requirements.txt" in dev and "pytest==" in dev and "pytest-qt==" in dev


def test_build_removes_buildenv_unless_kept() -> None:
    assert 'if /i not "%~1"=="--keep-env" rmdir /s /q .buildenv' in _text("build.bat")
