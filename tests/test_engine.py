from __future__ import annotations

import threading
import time

import chess
import chess.engine
import pytest

from chessvision.engine.discovery import EngineValidationError, validate_engine
from chessvision.engine.score import format_score, mate_for, mover_cp, terminal_score
from chessvision.engine.service import AnalysisUpdate, EngineService, EngineStatus
from chessvision.engine.strength import FULL_STRENGTH, make_limit

Cp, Mate = chess.engine.Cp, chess.engine.Mate


# --- score formatting / normalisation ------------------------------------------------------

@pytest.mark.parametrize("score,text", [
    (Cp(35), "+0.35"), (Cp(-120), "-1.20"), (Cp(0), "+0.00"),
    (Mate(3), "M3"), (Mate(-2), "-M2"),
])
def test_format_score(score: chess.engine.Score, text: str) -> None:
    assert format_score(score) == text


def test_black_pov_is_normalised_to_white() -> None:
    pov = chess.engine.PovScore(Cp(50), chess.BLACK)  # Black thinks +0.50
    assert format_score(pov.white()) == "-0.50"
    assert mover_cp(pov.white(), chess.BLACK) == 50


def test_terminal_scores() -> None:
    mated = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
    s = terminal_score(mated)
    assert s is not None and format_score(s) == "0-1" and mover_cp(s, chess.BLACK) > 9000
    assert mate_for(s, chess.BLACK) == 0 and mate_for(s, chess.WHITE) is None
    stale = chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    assert terminal_score(stale) == Cp(0)
    assert terminal_score(chess.Board()) is None


def test_mate_for() -> None:
    assert mate_for(Mate(3), chess.WHITE) == 3 and mate_for(Mate(3), chess.BLACK) is None
    assert mate_for(Mate(-2), chess.BLACK) == 2


# --- strength ----------------------------------------------------------------------------

def test_engine_always_full_strength() -> None:
    from chessvision.config import EngineConfig

    assert FULL_STRENGTH == {"UCI_LimitStrength": False, "Skill Level": 20}
    assert not any(hasattr(EngineConfig(), k) for k in ("elo", "limit_strength"))


def test_make_limit() -> None:
    lim = make_limit(12, 0.5)
    assert lim.depth == 12 and lim.time == 0.5
    assert make_limit(None, None).depth == 18


# --- real engine -------------------------------------------------------------------------

def test_validate_rejects_non_engine(tmp_path) -> None:
    with pytest.raises(EngineValidationError):
        validate_engine(tmp_path / "missing")
    fake = tmp_path / "fake"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    with pytest.raises(EngineValidationError):
        validate_engine(fake, timeout=3)


@pytest.mark.engine
def test_validate_real_engine(stockfish_path: str) -> None:
    info = validate_engine(stockfish_path)
    assert "Stockfish" in info.name
    assert "Skill Level" in info.option_names


class Collector:
    def __init__(self) -> None:
        self.updates: list[AnalysisUpdate] = []
        self.statuses: list[EngineStatus] = []
        self.final = threading.Event()

    def on_update(self, u: AnalysisUpdate) -> None:
        self.updates.append(u)
        if u.final:
            self.final.set()

    def on_status(self, s: EngineStatus, msg: str) -> None:
        self.statuses.append(s)


@pytest.mark.engine
def test_service_multipv(stockfish_path: str) -> None:
    c = Collector()
    svc = EngineService(stockfish_path, c.on_update, c.on_status, options={"Threads": 1})
    svc.start()
    try:
        svc.submit(chess.Board(), make_limit(10, 5.0), multipv=3)
        assert c.final.wait(20)
        final = c.updates[-1]
        assert len(final.lines) == 3 and [ln.rank for ln in final.lines] == [1, 2, 3]
        assert len({ln.move for ln in final.lines}) == 3
        assert final.depth >= 10
    finally:
        svc.stop()


@pytest.mark.engine
def test_service_mate_score_white_pov(stockfish_path: str) -> None:
    c = Collector()
    svc = EngineService(stockfish_path, c.on_update, c.on_status)
    svc.start()
    try:
        # Black to move, Black mates in 1 (...Qh4#): White-POV score must be negative mate.
        b = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2")
        svc.submit(b, make_limit(8, 5.0), multipv=1)
        assert c.final.wait(20)
        line = c.updates[-1].lines[0]
        assert line.san == "Qh4#" and format_score(line.score) == "-M1"
    finally:
        svc.stop()


@pytest.mark.engine
def test_service_new_request_supersedes(stockfish_path: str) -> None:
    c = Collector()
    svc = EngineService(stockfish_path, c.on_update, c.on_status)
    svc.start()
    try:
        first = svc.submit(chess.Board(), make_limit(None, 30.0), multipv=1)
        time.sleep(0.5)
        b = chess.Board()
        b.push_uci("e2e4")
        second = svc.submit(b, make_limit(8, 5.0), multipv=1)
        assert c.final.wait(20)
        finals = [u for u in c.updates if u.final]
        assert finals[-1].request_id == second and all(u.request_id != first for u in finals)
    finally:
        svc.stop()


@pytest.mark.engine
def test_service_restarts_after_crash(stockfish_path: str) -> None:
    c = Collector()
    svc = EngineService(stockfish_path, c.on_update, c.on_status, max_restarts=2)
    svc.start()
    try:
        svc.submit(chess.Board(), make_limit(None, 3.0), multipv=1)
        deadline = time.time() + 10
        while svc.status != EngineStatus.ANALYSING and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.3)
        svc._kill_engine_process_for_test()
        assert c.final.wait(30), c.statuses
        assert EngineStatus.STARTING in c.statuses[2:]  # restarted after the crash
    finally:
        svc.stop()


def test_service_missing_binary_reports_status(tmp_path) -> None:
    c = Collector()
    svc = EngineService(str(tmp_path / "nope"), c.on_update, c.on_status)
    svc.start()
    try:
        svc.submit(chess.Board(), make_limit(5, 1.0))
        deadline = time.time() + 5
        while EngineStatus.MISSING not in c.statuses and time.time() < deadline:
            time.sleep(0.05)
        assert EngineStatus.MISSING in c.statuses
    finally:
        svc.stop()


def test_finds_stockfish_unzipped_into_app_folder(tmp_path, monkeypatch) -> None:
    """Non-technical setup: the official zip unpacked inside the app folder."""
    import sys

    from chessvision.engine import discovery

    name = "stockfish-windows-x86-64-avx2.exe" if sys.platform == "win32" else "stockfish-ubuntu-x86-64-avx2"
    exe = tmp_path / "stockfish" / name
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    (tmp_path / "stockfish" / "README.md").write_text("not an engine")
    monkeypatch.setattr(discovery, "app_folder", lambda: tmp_path)
    monkeypatch.setattr(discovery.shutil, "which", lambda n: None)
    monkeypatch.setattr(discovery.Path, "home", staticmethod(lambda: tmp_path / "nohome"))
    assert exe in discovery.candidate_paths()
    assert tmp_path / "stockfish" / "README.md" not in discovery.candidate_paths()


def test_app_folder_is_project_root() -> None:
    from chessvision.engine.discovery import app_folder

    assert (app_folder() / "pyproject.toml").exists()


@pytest.mark.engine
def test_bot_move_is_the_full_strength_top_line(stockfish_path: str) -> None:
    """What the bot plays (the service's final top line) is Stockfish's own best move."""
    from chessvision.engine.discovery import popen_engine

    board = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3")
    limit = chess.engine.Limit(depth=12)
    c = Collector()
    svc = EngineService(stockfish_path, c.on_update, c.on_status, options={**FULL_STRENGTH, "Threads": 1})
    svc.start()
    try:
        svc.submit(board, limit, multipv=1)
        assert c.final.wait(30)
        played = c.updates[-1].lines[0].move
    finally:
        svc.stop()
    engine = popen_engine(stockfish_path)
    try:
        engine.configure({**FULL_STRENGTH, "Threads": 1})
        assert played == engine.analyse(board, limit)["pv"][0]
    finally:
        engine.quit()
