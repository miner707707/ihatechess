"""Find a Stockfish binary and check that it speaks UCI."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import chess.engine

log = logging.getLogger(__name__)


class EngineValidationError(RuntimeError):
    pass


@dataclass
class EngineInfo:
    path: str
    name: str
    option_names: set[str] = field(default_factory=set)


def app_folder() -> Path:
    """The folder the user unzipped the app into (project root)."""
    from chessvision.appinfo import user_root

    return user_root()


def _looks_like_engine(p: Path) -> bool:
    if not p.is_file():
        return False
    if sys.platform == "win32":
        return p.suffix.lower() == ".exe"
    return p.suffix == "" and os.access(p, os.X_OK)


def candidate_paths() -> list[Path]:
    names = ["stockfish.exe"] if sys.platform == "win32" else ["stockfish"]
    found: list[Path] = []
    for name in names:
        hit = shutil.which(name)
        if hit:
            found.append(Path(hit))
    home = Path.home()
    # Easiest for non-technical users: unzip Stockfish into the app folder (or leave it
    # in Downloads). Official downloads unpack to "stockfish/stockfish-<platform>[.exe]".
    for base in (app_folder(), home / "Downloads"):
        if base.exists():
            found.extend(p for p in sorted(base.glob("stockfish*")) + sorted(base.glob("stockfish*/stockfish*"))
                         + sorted(base.glob("stockfish*/*/stockfish*")) if _looks_like_engine(p))
    if sys.platform == "win32":
        bases = [Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")),
                 Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local"))),
                 home / "Downloads"]
        for base in bases:
            if base.exists():
                found.extend(sorted(base.glob("stockfish*/stockfish*.exe")))
    else:
        found += [Path("/opt/homebrew/bin/stockfish"), Path("/usr/local/bin/stockfish"),
                  Path("/usr/games/stockfish"), Path("/usr/bin/stockfish"), home / "bin" / "stockfish"]
    return [p for p in dict.fromkeys(found) if p.is_file()]


def find_stockfish(configured: str = "") -> Path | None:
    if configured:
        p = Path(configured).expanduser()
        return p if p.is_file() else None
    cands = candidate_paths()
    return cands[0] if cands else None


def popen_engine(path: str | Path, timeout: float = 15.0) -> chess.engine.SimpleEngine:
    """Start a UCI engine. On Windows, without flashing a console window."""
    extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    return chess.engine.SimpleEngine.popen_uci(str(path), timeout=timeout, **extra)


def validate_engine(path: str | Path, timeout: float = 10.0) -> EngineInfo:
    """Start the binary, complete the UCI handshake, read its options, quit."""
    path = str(path)
    if not Path(path).is_file():
        raise EngineValidationError(f"Engine binary not found: {path}")
    try:
        engine = popen_engine(path, timeout)
    except (OSError, chess.engine.EngineError, TimeoutError) as exc:
        raise EngineValidationError(f"{path} did not respond to UCI: {exc}") from exc
    try:
        name = engine.id.get("name", Path(path).name)
        info = EngineInfo(path=path, name=name, option_names=set(engine.options.keys()))
    finally:
        try:
            engine.quit()
        except chess.engine.EngineError:
            pass
    log.info("Engine OK: %s (%s)", info.name, path)
    return info

