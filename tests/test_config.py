from __future__ import annotations

import json
from pathlib import Path

from chessvision.config import AppConfig, Region, load_config, save_config


def test_roundtrip(tmp_path: Path) -> None:
    cfg = AppConfig()
    cfg.capture.region = Region(10, 20, 400, 400)
    cfg.board.player_color = "black"
    cfg.engine.multipv = 5
    path = save_config(cfg, tmp_path / "config.json")
    loaded = load_config(path)
    assert loaded == cfg
    assert loaded.capture.region.is_set and not loaded.board.white_at_bottom


def test_tolerates_unknown_and_missing_keys(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"engine": {"elo": 1500, "bogus": 1}, "nope": True}))
    cfg = load_config(path)
    assert cfg.engine.multipv == 3 and not hasattr(cfg.engine, "elo")  # old Elo setting is dropped


def test_corrupt_file_falls_back(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{not json")
    assert load_config(path) == AppConfig()


def test_flip_xor_color() -> None:
    cfg = AppConfig()
    assert cfg.board.white_at_bottom
    cfg.board.flipped = True
    assert not cfg.board.white_at_bottom
