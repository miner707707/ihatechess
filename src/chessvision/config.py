"""Application configuration: plain dataclasses persisted to ``config.json``.

Every tunable number (capture rate, recognition thresholds, engine limits,
classification thresholds) lives here so behaviour can be changed without code
edits. Loading is tolerant: unknown keys are ignored and missing keys fall back
to defaults, so old config files keep working after upgrades.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import os
import tempfile
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, TypeVar

import platformdirs

from chessvision.appinfo import APP_AUTHOR, APP_ID

log = logging.getLogger(__name__)

PlayerColor = Literal["white", "black"]


@dataclass
class Region:
    """Screen region in Qt *logical* (device-independent) global coordinates."""

    left: int = 0
    top: int = 0
    width: int = 0
    height: int = 0

    @property
    def is_set(self) -> bool:
        return self.width > 0 and self.height > 0


@dataclass
class CaptureConfig:
    region: Region = field(default_factory=Region)
    interval_s: float = 0.4  # 2.5 captures/s; the spec asks for >= 2/s
    hash_size: int = 16  # side of the downscaled image used for change detection
    change_threshold: int = 3  # hash bits that must differ to count as a change
    stable_frames: int = 2  # identical recognitions needed before a position is accepted
    overlay_settle_s: float = 0.12  # ignore frames grabbed right after the overlay repainted
    board_lost_frames: int = 5  # consecutive misses before reporting "board not found"


@dataclass
class BoardConfig:
    player_color: PlayerColor = "white"
    flipped: bool = False  # XOR with player_color: True shows the other side at the bottom
    # Optional manual board quad (TL, TR, BR, BL) in capture-image pixels, used when
    # automatic grid detection fails. None = auto-detect.
    corners: list[list[float]] | None = None

    @property
    def white_at_bottom(self) -> bool:
        return (self.player_color == "white") != self.flipped


@dataclass
class RecognitionConfig:
    method: Literal["template", "ml"] = "template"
    piece_set: str = "default"
    min_square_confidence: float = 0.55
    data_dir: str = ""  # empty = platform user data dir


@dataclass
class EngineConfig:
    path: str = ""  # empty = auto-detect
    depth: int | None = 20
    time_limit_s: float | None = 2.0
    multipv: int = 3
    threads: int = 1
    hash_mb: int = 128
    review_depth: int = 16
    review_time_limit_s: float | None = None
    bot_think_s: float = 2.0  # "Play vs bot": fixed thinking time per move, always full strength
    max_restarts: int = 3


@dataclass
class OverlayConfig:
    show_arrows: bool = True
    show_eval_bar: bool = True
    arrow_width: float = 0.16  # fraction of a square
    arrow_opacity: float = 0.75  # kept <= 0.85 so the overlay can be removed from captures
    arrow_colors: list[str] = field(default_factory=lambda: ["#00FF3C", "#2D7DFF", "#FFD400"])
    eval_bar_side: Literal["left", "right"] = "left"
    eval_bar_width_px: int = 22


@dataclass
class AnalysisConfig:
    win_prob_model: str = "lichess"
    classify_by: Literal["expected_points", "cpl", "win_pct"] = "expected_points"
    # Expected-points thresholds (Chess.com's published scale; 1.00 = a full point).
    ep_best_max: float = 0.005  # rounding noise still counts as Best
    ep_excellent_max: float = 0.02
    ep_good_max: float = 0.05
    ep_inaccuracy_max: float = 0.10
    ep_mistake_max: float = 0.20  # more than this is a blunder
    great_min_gap: float = 0.10  # Great: every other move would lose at least this much
    # Centipawn-loss thresholds (mover's point of view).
    best_max_cpl: int = 10
    excellent_max_cpl: int = 25
    good_max_cpl: int = 50
    inaccuracy_max_cpl: int = 100
    mistake_max_cpl: int = 250  # >= this is a blunder
    # Win-percentage-drop thresholds, used when classify_by == "win_pct".
    best_max_win_drop: float = 1.0
    inaccuracy_min_win_drop: float = 5.0
    mistake_min_win_drop: float = 10.0
    blunder_min_win_drop: float = 15.0
    decided_threshold_cp: int = 600
    cpl_cap: int = 1000
    mate_score_cp: int = 10000
    missed_mate_is_blunder: bool = True
    great_gap_cp: int = 200
    missed_win_from_cp: int = 300  # mover was at least this much better...
    missed_win_to_cp: int = 100  # ...and is now within +/- this (no longer winning)
    brilliant_min_eval_cp: int = 100  # mover must be at least this much better after the sacrifice
    brilliant_min_sacrifice: int = 2  # pawn units given up (a piece for a pawn = 2)
    use_opening_book: bool = True
    book_max_ply: int = 30


@dataclass
class UiConfig:
    show_splash: bool = True
    splash_min_seconds: float = 3.5  # click the splash to skip once loading is done
    gallery_dir: str = ""  # empty = <app folder>/gallery
    auto_analyse: bool = True  # analyse every position on the board automatically
    piece_set: str = "celtic"  # folder in assets/pieces, or "glyph"
    board_theme: str = "green"  # green | blue | brown | slate
    show_coordinates: bool = True
    reduce_motion: bool = False  # no slides, short fades; the system's reduce-motion setting also counts
    check_updates: bool = True  # online: ask the website once per start whether a newer version exists


@dataclass
class LibraryConfig:
    path: str = ""  # empty = <user data dir>/library.sqlite3
    chesscom_username: str = ""  # public Chess.com username to sync (no password, ever)
    timeout_s: float = 20.0  # per request to an online game source
    page_size: int = 200  # games per page in the Library list


@dataclass
class CoachConfig:
    persona: str = "pip"  # id from coach/personas.py
    games: int = 20  # how many recent games "Analyse my recent games" looks at
    batch_depth: int = 10  # engine depth per move for that batch (the full review uses engine.review_depth)
    ai_url: str = ""  # Ihatechess backend for the AI coach (online, Pro); empty = AI coach off


@dataclass
class ProConfig:
    licence: str = ""  # signed Pro licence key (checked offline against pro/keys.py's public key)


@dataclass
class AppConfig:
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    board: BoardConfig = field(default_factory=BoardConfig)
    recognition: RecognitionConfig = field(default_factory=RecognitionConfig)
    engine: EngineConfig = field(default_factory=EngineConfig)
    overlay: OverlayConfig = field(default_factory=OverlayConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    ui: UiConfig = field(default_factory=UiConfig)
    library: LibraryConfig = field(default_factory=LibraryConfig)
    coach: CoachConfig = field(default_factory=CoachConfig)
    pro: ProConfig = field(default_factory=ProConfig)
    debug: bool = False
    fair_play_acknowledged: bool = False


T = TypeVar("T")


def to_dict(obj: Any) -> dict[str, Any]:
    return dataclasses.asdict(obj)


def from_dict(cls: type[T], data: dict[str, Any]) -> T:
    """Build dataclass ``cls`` from ``data``, recursing into nested dataclasses.

    Unknown keys are dropped (with a debug log) and missing keys use defaults.
    """
    hints = typing.get_type_hints(cls)
    kwargs: dict[str, Any] = {}
    for f in dataclasses.fields(cls):  # type: ignore[arg-type]
        if f.name not in data:
            continue
        value = data[f.name]
        ftype = hints[f.name]
        if dataclasses.is_dataclass(ftype) and isinstance(value, dict):
            value = from_dict(ftype, value)  # type: ignore[arg-type]
        kwargs[f.name] = value
    unknown = set(data) - {f.name for f in dataclasses.fields(cls)}  # type: ignore[arg-type]
    if unknown:
        log.debug("Ignoring unknown config keys for %s: %s", cls.__name__, sorted(unknown))
    return cls(**kwargs)


def default_config_dir() -> Path:
    return Path(platformdirs.user_config_dir(APP_ID, APP_AUTHOR))


def default_data_dir() -> Path:
    return Path(platformdirs.user_data_dir(APP_ID, APP_AUTHOR))


def default_config_path() -> Path:
    return default_config_dir() / "config.json"


def library_path_for(cfg: AppConfig) -> Path:
    return Path(cfg.library.path) if cfg.library.path else default_data_dir() / "library.sqlite3"


def data_dir_for(cfg: AppConfig) -> Path:
    return Path(cfg.recognition.data_dir) if cfg.recognition.data_dir else default_data_dir()


def load_config(path: Path | None = None) -> AppConfig:
    path = path or default_config_path()
    if not path.exists():
        return AppConfig()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("config root is not an object")
        return from_dict(AppConfig, data)
    except (OSError, ValueError, TypeError) as exc:
        log.warning("Could not read config %s (%s); using defaults", path, exc)
        return AppConfig()


def save_config(cfg: AppConfig, path: Path | None = None) -> Path:
    """Write the config atomically (temp file + rename)."""
    path = path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(to_dict(cfg), indent=2, sort_keys=True)
    fd, tmp = tempfile.mkstemp(prefix=".config-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path
