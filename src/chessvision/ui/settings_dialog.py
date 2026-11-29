"""Settings: board colours, piece design, display options, engine, pictures, about/credits."""

from __future__ import annotations

import json
from collections.abc import Callable

import chess
from PyQt6.QtCore import QSize, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QTabWidget,
    QTextBrowser, QVBoxLayout, QWidget)

from chessvision.appinfo import APP_NAME, FAIR_PLAY_NOTICE, __version__
from chessvision.config import AppConfig
from chessvision.gallery import gallery_dir_for
from chessvision.ui.pieces import BOARD_THEMES, PIECE_SETS, piece_pixmap, set_available
from chessvision.ui.theme import SPACE, assets_dir


def _swatch(light: str, dark: str, size: int = 40) -> QIcon:
    pm = QPixmap(size, size)
    p = QPainter(pm)
    h = size / 2
    for r in range(2):
        for c in range(2):
            p.fillRect(int(c * h), int(r * h), int(h + 1), int(h + 1), QColor(light if (r + c) % 2 == 0 else dark))
    p.end()
    return QIcon(pm)


class PiecePreview(QLabel):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(SPACE(7))

    def show_set(self, folder: str, light: str, dark: str) -> None:
        s = SPACE(6)
        pieces = [chess.Piece(t, c) for c in (chess.WHITE, chess.BLACK)
                  for t in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN)]
        pm = QPixmap(s * 6, s * 2)
        p = QPainter(pm)
        for i, pc in enumerate(pieces):
            x, y = (i % 6) * s, (i // 6) * s
            p.fillRect(x, y, s, s, QColor(light if ((i % 6) + (i // 6)) % 2 == 0 else dark))
            p.drawPixmap(x, y, piece_pixmap(pc, s, 1.0, folder))
        p.end()
        self.setPixmap(pm)


class SettingsDialog(QDialog):
    def __init__(self, cfg: AppConfig, apply: Callable[[], None], open_engine: Callable[[], None],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self._apply = apply
        self.setWindowTitle("Settings")
        tabs = QTabWidget()
        tabs.addTab(self._board_tab(), "Board")
        tabs.addTab(self._analysis_tab(open_engine), "Analysis")
        tabs.addTab(self._about_tab(), "About")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)
        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
        lay.addWidget(buttons)
        self.resize(560, 560)

    # ---------------------------------------------------------------- board
    def _board_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(SPACE(1.5))
        lay.addWidget(QLabel("Board colours"))
        row = QHBoxLayout()
        self.theme_group = QButtonGroup(self)
        for t in BOARD_THEMES:
            b = QPushButton(t.label)
            b.setCheckable(True)
            b.setIcon(_swatch(t.light, t.dark))
            b.setIconSize(QSize(SPACE(3), SPACE(3)))
            b.setChecked(t.key == self.cfg.ui.board_theme)
            b.clicked.connect(lambda _=False, k=t.key: self._set("board_theme", k))
            self.theme_group.addButton(b)
            row.addWidget(b)
        lay.addLayout(row)
        lay.addWidget(QLabel("Piece design"))
        self.piece_combo = QComboBox()
        for s in PIECE_SETS:
            if set_available(s.folder):
                self.piece_combo.addItem(s.label, s.folder)
        idx = self.piece_combo.findData(self.cfg.ui.piece_set)
        self.piece_combo.setCurrentIndex(max(0, idx))
        self.piece_combo.currentIndexChanged.connect(
            lambda _i: self._set("piece_set", self.piece_combo.currentData()))
        lay.addWidget(self.piece_combo)
        self.preview = PiecePreview()
        lay.addWidget(self.preview)
        for attr, text in (("show_coordinates", "Show coordinates (a–h, 1–8)"),
                           ("reduce_motion", "Reduce motion (no sliding, short fades)")):
            box = QCheckBox(text)
            box.setChecked(getattr(self.cfg.ui, attr))
            box.toggled.connect(lambda on, a=attr: self._set(a, bool(on)))
            lay.addWidget(box)
        arrows = QCheckBox("Show engine arrows")
        arrows.setChecked(self.cfg.overlay.show_arrows)
        arrows.toggled.connect(self._set_arrows)
        lay.addWidget(arrows)
        lay.addStretch(1)
        self._refresh_preview()
        return w

    def _refresh_preview(self) -> None:
        t = next((t for t in BOARD_THEMES if t.key == self.cfg.ui.board_theme), BOARD_THEMES[0])
        self.preview.show_set(self.cfg.ui.piece_set, t.light, t.dark)

    def _set(self, attr: str, value: object) -> None:
        setattr(self.cfg.ui, attr, value)
        self._refresh_preview()
        self._apply()

    def _set_arrows(self, on: bool) -> None:
        self.cfg.overlay.show_arrows = bool(on)
        self._apply()

    # ---------------------------------------------------------------- analysis
    def _analysis_tab(self, open_engine: Callable[[], None]) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(SPACE(1.5))
        auto = QCheckBox("Calculate every position automatically")
        auto.setChecked(self.cfg.ui.auto_analyse)
        auto.toggled.connect(lambda on: self._set("auto_analyse", bool(on)))
        lay.addWidget(auto)
        mode = QComboBox()
        mode.addItem("Chess.com-style (expected points)", "expected_points")
        mode.addItem("Centipawn loss", "cpl")
        mode.addItem("Lichess-style (win % drop)", "win_pct")
        mode.setCurrentIndex(max(0, mode.findData(self.cfg.analysis.classify_by)))
        mode.currentIndexChanged.connect(lambda _i: self._set_mode(mode.currentData()))
        lay.addWidget(QLabel("How moves are graded in the review"))
        lay.addWidget(mode)
        eng = QPushButton("Engine settings… (Stockfish path, depth, lines)")
        eng.clicked.connect(open_engine)
        lay.addWidget(eng)
        lay.addSpacing(SPACE(2))
        splash = QCheckBox("Show the loading screen with pictures and fun facts")
        splash.setChecked(self.cfg.ui.show_splash)
        splash.toggled.connect(lambda on: self._set("show_splash", bool(on)))
        lay.addWidget(splash)
        pics = QPushButton("Open the pictures folder")
        folder = gallery_dir_for(self.cfg.ui.gallery_dir)
        pics.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        lay.addWidget(pics)
        tip = QLabel("Add your own pictures there. The file name becomes the caption.")
        tip.setObjectName("caption")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        lay.addStretch(1)
        return w

    def _set_mode(self, mode: str) -> None:
        self.cfg.analysis.classify_by = mode  # type: ignore[assignment]
        self._apply()

    # ---------------------------------------------------------------- about
    def _about_tab(self) -> QWidget:
        text = QTextBrowser()
        text.setOpenExternalLinks(True)
        credits = ""
        cfile = gallery_dir_for(self.cfg.ui.gallery_dir) / "credits.json"
        if cfile.exists():
            try:
                items = json.loads(cfile.read_text(encoding="utf-8"))
                credits = "".join(f"<li>{k.rsplit('.', 1)[0]}: {v}</li>" for k, v in items.items())
            except (OSError, ValueError):
                credits = ""
        pieces = (assets_dir() / "pieces" / "CREDITS.md").exists()
        text.setHtml(f"""
<h2>{APP_NAME} {__version__}</h2>
<p>Free software under the GNU GPL v3 or later. No warranty.</p>
<p><b>Fair play.</b> {FAIR_PLAY_NOTICE}</p>
<h3>Credits</h3>
<ul>
<li>Chess engine: Stockfish (GPLv3), stockfishchess.org</li>
<li>Piece designs: from the Lichess project; authors and licences in assets/pieces/CREDITS.md{'' if pieces else ' (missing)'}</li>
<li>Fonts: Anton and Work Sans (SIL Open Font License); chess symbols from DejaVu Sans</li>
<li>Icons: Lucide (ISC)</li>
<li>Opening names: lichess-org/chess-openings (CC0)</li>
</ul>
{f'<h3>Photos (Wikimedia Commons)</h3><ul>{credits}</ul>' if credits else ''}
""")
        return text
