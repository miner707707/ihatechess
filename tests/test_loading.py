from __future__ import annotations

import re
from pathlib import Path

import pytest

from chessvision.funfacts import FACTS, TIPS, FactCycler
from chessvision.gallery import caption_from_name, load_banner, load_pictures
from chessvision.ui.theme import CONTRAST_PAIRS, contrast_ratio


def test_fact_cycler_shows_everything_before_repeating() -> None:
    c = FactCycler(seed=1)
    first_round = [c.next() for _ in range(len(FACTS) + len(TIPS))]
    assert sorted(first_round) == sorted((*FACTS, *TIPS))
    nxt = c.next()
    assert nxt != first_round[-1]


def test_fact_cycler_rejects_empty() -> None:
    with pytest.raises(ValueError):
        FactCycler([])


@pytest.mark.parametrize("name,caption", [
    ("Magnus Carlsen.jpg", "Magnus Carlsen"), ("Witty_Alien.png", "Witty Alien"),
    ("picture-3.jpg", ""), ("IMG_2041.jpg", ""), ("photo 2.png", "")])
def test_caption_from_file_name(name: str, caption: str) -> None:
    assert caption_from_name(Path(name)) == caption


def test_gallery_folder(tmp_path: Path) -> None:
    from PIL import Image

    Image.new("RGB", (40, 30), "red").save(tmp_path / "b.png")
    Image.new("RGB", (40, 30), "blue").save(tmp_path / "A Legend.jpg")
    (tmp_path / "notes.txt").write_text("not a picture")
    (tmp_path / "captions.json").write_text('{"b.png": "Custom"}')
    pics = load_pictures(tmp_path)
    assert [(p.path.name, p.caption) for p in pics] == [("A Legend.jpg", "A Legend"), ("b.png", "Custom")]
    assert load_pictures(tmp_path / "missing") == []
    assert load_banner(tmp_path) == ["Ihatechess"]
    assert load_banner(tmp_path, load_pictures(tmp_path)) == ["A Legend", "Custom"]
    (tmp_path / "banner.txt").write_text("# comment\nMagnus Carlsen\n\nWitty Alien\n")
    assert load_banner(tmp_path) == ["Magnus Carlsen", "Witty Alien"]


def test_gallery_falls_back_to_bundled_licensed_photos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The public .exe has no gallery pictures (gallery/ is private): rather than an empty slideshow,
    # the loading screens show the openly licensed photos in assets/photos. Any real pictures still win.
    from PIL import Image

    from chessvision import appinfo
    from chessvision.gallery import default_gallery_dir

    user, bundle = tmp_path / "user", tmp_path / "bundle"
    for d in (user / "gallery", bundle / "gallery", bundle / "assets" / "photos"):
        d.mkdir(parents=True)
    monkeypatch.setattr(appinfo, "user_root", lambda: user)
    monkeypatch.setattr(appinfo, "resource_root", lambda: bundle)
    assert default_gallery_dir() == bundle / "assets" / "photos"
    Image.new("RGB", (4, 4)).save(bundle / "gallery" / "x.png")
    assert default_gallery_dir() == bundle / "gallery"
    Image.new("RGB", (4, 4)).save(user / "gallery" / "mine.jpg")
    assert default_gallery_dir() == user / "gallery"


def test_bundled_photos_all_have_a_recorded_licence() -> None:
    pics = load_pictures(Path(__file__).resolve().parents[1] / "assets" / "photos")
    assert len(pics) >= 5
    for p in pics:
        assert re.search(r"\b(CC0|CC BY(-SA)? \d|public domain)", p.credit, re.I), f"{p.path.name}: no licence credit"


def test_theme_contrast_meets_wcag_aa() -> None:
    for name, fg, bg in CONTRAST_PAIRS:
        assert contrast_ratio(fg, bg) >= 4.5, f"{name}: {contrast_ratio(fg, bg):.2f}"
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)


pytest.importorskip("PyQt6")


@pytest.mark.gui
def test_fonts_load(qapp) -> None:
    from PyQt6.QtGui import QFontDatabase

    from chessvision.ui.theme import DISPLAY_FAMILY, load_fonts

    assert load_fonts()
    assert DISPLAY_FAMILY in QFontDatabase.families()


def _pictures(tmp_path: Path):
    from PIL import Image

    from chessvision.gallery import load_pictures as lp

    Image.new("RGB", (300, 400), (200, 30, 30)).save(tmp_path / "Magnus Carlsen.jpg")
    Image.new("RGB", (400, 300), (30, 30, 200)).save(tmp_path / "picture-2.jpg")
    return lp(tmp_path)


@pytest.mark.gui
def test_slideshow_animates_and_crossfades(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.loading import SlideshowView

    view = SlideshowView(_pictures(tmp_path))
    qtbot.addWidget(view)
    view.resize(300, 300)
    view.set_time(1.0)
    assert view.current_index() == 0
    a = view.grab().toImage()
    view.set_time(SlideshowView.SLIDE_S + 2.0)
    assert view.current_index() == 1
    b = view.grab().toImage()
    assert a.pixelColor(150, 100) != b.pixelColor(150, 100)  # red photo, then blue photo


@pytest.mark.gui
def test_slideshow_without_pictures_draws_falling_pieces(qtbot) -> None:
    from chessvision.ui.loading import SlideshowView

    view = SlideshowView([])
    qtbot.addWidget(view)
    view.resize(240, 240)
    view.set_time(0.5)
    a = view.grab().toImage()
    view.set_time(2.5)
    b = view.grab().toImage()
    assert a != b  # pieces moved


@pytest.mark.gui
def test_panel_and_splash(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.loading import KnightLoader, SplashScreen

    k = KnightLoader()
    qtbot.addWidget(k)
    k.set_time(0.1)
    first = k.grab().toImage()
    k.set_time(0.1 + KnightLoader.HOP_S)
    assert k.grab().toImage() != first  # the knight hopped

    splash = SplashScreen(_pictures(tmp_path), ["Magnus Carlsen", "Witty Alien"])
    qtbot.addWidget(splash)
    splash.show()
    splash.set_status("Waking up Stockfish…", 0.5)
    splash.panel.set_time(3.0)
    assert splash.panel.status == "Waking up Stockfish…"
    assert splash.panel.facts.text  # a fact is showing
    done = []
    splash.fade_out(lambda: done.append(True), ms=50)
    qtbot.waitUntil(lambda: bool(done), timeout=2000)


@pytest.mark.gui
def test_review_shows_and_closes_loading_dialog(qtbot, tmp_path: Path, stockfish_path: str) -> None:
    import chess

    from chessvision.config import AppConfig, load_config, save_config
    from chessvision.ui.app import MainWindow

    cfg = AppConfig()
    cfg.engine.path = stockfish_path
    cfg.engine.review_depth = 6
    cfg.recognition.data_dir = str(tmp_path / "data")
    cfg.ui.gallery_dir = str(tmp_path / "gallery")
    cfg.fair_play_acknowledged = True
    path = tmp_path / "config.json"
    save_config(cfg, path)
    win = MainWindow(load_config(path), path)
    qtbot.addWidget(win)
    b = chess.Board()
    for san in ["e4", "e5", "Nf3", "Nc6"]:
        b.push_san(san)
    win.game.set_board(b)
    win.start_review()
    assert win._review_loader is not None and win._review_loader.isVisible()
    qtbot.waitUntil(lambda: win.review is not None, timeout=30000)
    assert win._review_loader is None
    win.close()
