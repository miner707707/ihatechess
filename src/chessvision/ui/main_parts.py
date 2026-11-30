"""Main window layout and the interactive-board actions (mixin for MainWindow).

Layout: header (logo, wordmark, nav, engine/export, hamburger) / board with
eval bar and navigation / thin divider / right column pages
(ANALYSE, REVIEW, SCREEN SYNC).
"""

from __future__ import annotations

import logging
import threading

import chess
import chess.engine
from PyQt6.QtCore import (
    QAbstractAnimation, QEasingCurve, QParallelAnimationGroup, QPoint, QPropertyAnimation, Qt, QTimer)
from PyQt6.QtGui import QGuiApplication, QKeyEvent, QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGraphicsOpacityEffect, QGridLayout, QGroupBox,
    QFileDialog, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QScrollArea, QStackedWidget,
    QVBoxLayout, QWidget)

from chessvision.analysis.move_classifier import Category
from chessvision.analysis.openings import OpeningBook
from chessvision.appinfo import FAIR_PLAY_NOTICE
from chessvision.engine.score import format_score, terminal_score
from chessvision.engine.service import AnalysisUpdate, EngineStatus
from chessvision.engine.strength import make_limit
from chessvision.game import GameModel, ImportError_
from chessvision.ui.board_view import BoardView
from chessvision.ui.panels import MoveListView, PiecePalette, SummaryCards, TopMovesView, heading, hrule
from chessvision.ui.pieces import board_theme, icon
from chessvision.ui.theme import PALETTE, SPACE, brand_file
from chessvision.ui.widgets import BoardPreview, ReviewTable

log = logging.getLogger(__name__)

PANEL_WIDTH = 460


def _button(text: str, slot, tip: str = "", name: str = "", checkable: bool = False,  # type: ignore[no-untyped-def]
            icon_name: str = "", icon_color: str = PALETTE.espresso) -> QPushButton:
    b = QPushButton(text)
    if icon_name:
        b.setIcon(icon(icon_name, icon_color))
    if name:
        b.setObjectName(name)
    if tip:
        b.setToolTip(tip)
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(slot)
    return b


def _row(*widgets: QWidget, stretch_last: bool = False) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(SPACE(1))
    for w in widgets:
        lay.addWidget(w)
    if not stretch_last:
        lay.addStretch(1)
    return lay


def _scroll(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sa.setWidget(inner)
    return sa


class AnalyseBoardMixin:
    """Mixed into MainWindow; relies on its cfg, engine, tracker, loop, overlay, bridge, info()."""

    # ================================================================ layout
    def _build_ui(self) -> None:  # noqa: PLR0915 - one place that assembles the window
        self.game = GameModel()
        self._lines = []
        self._review_moves: list[chess.Move] = []
        self._book = OpeningBook()
        self._panel_anim: QPropertyAnimation | None = None
        self._bot_request: int | None = None  # engine request id while the bot is thinking

        # ---- header
        header = QWidget()
        header.setObjectName("header")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(SPACE(3), SPACE(1.5), SPACE(3), SPACE(1.5))
        hl.setSpacing(SPACE(2))
        logo = QLabel()
        pm = QPixmap(str(brand_file("logo.png")))
        if not pm.isNull():
            logo.setPixmap(pm.scaled(SPACE(5), SPACE(5), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        word = QLabel(f"I<span style='color:{PALETTE.danger}'>HATE</span>CHESS")
        word.setObjectName("h1")
        word.setStyleSheet("font-size: 30px;")
        hl.addWidget(logo)
        hl.addWidget(word)
        hl.addStretch(1)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons = []
        for i, name in enumerate(("Analyse", "Review", "Screen sync", "Games", "Coach", "Pro")):
            b = _button(name, lambda _=False, k=i: self.set_page(k), name="nav", checkable=True)
            self.nav_group.addButton(b)
            self.nav_buttons.append(b)
            hl.addWidget(b)
        self.nav_buttons[0].setChecked(True)
        hl.addSpacing(SPACE(2))
        self.btn_settings = _button("", self.open_settings, "Settings: board, pieces, engine, about",
                                    name="toolbar", icon_name="settings")
        self.btn_share = _button("", self.show_share_menu, "Share: copy PGN / FEN, save PGN file",
                                 name="toolbar", icon_name="share-2")
        self.btn_menu = _button("", self.toggle_side_panel, "Show or hide the side panel",
                                name="toolbar", icon_name="menu")
        for b in (self.btn_settings, self.btn_share, self.btn_menu):
            hl.addWidget(b)

        # ---- board column
        self.board_view = BoardView()
        self.board_view.move_made.connect(self.on_board_move)
        self.board_view.square_edited.connect(self.on_square_edited)
        self.board_view.idle.connect(self._maybe_bot_move)
        self.board_view.set_white_bottom(self.cfg.board.white_at_bottom)
        self.board_view.show_arrows = self.cfg.overlay.show_arrows
        nav = QHBoxLayout()
        nav.setSpacing(SPACE(1))
        self.btn_first = _button("", self.go_start, "First position (Home)", name="navbtn", icon_name="chevrons-left")
        self.btn_back = _button("", self.go_back, "Back one move (←)", name="navbtn", icon_name="chevron-left")
        self.btn_fwd = _button("", self.go_forward, "Forward one move (→)", name="navbtn", icon_name="chevron-right")
        self.btn_last = _button("", self.go_end, "Last position (End)", name="navbtn", icon_name="chevrons-right")
        self.btn_takeback = _button("Take back", self.take_back, "Undo the shown move (Ctrl+Z)", icon_name="undo-2")
        self.btn_reset = _button("Reset", self.reset_board, "Back to the starting position, new game",
                                 icon_name="rotate-ccw")
        for b in (self.btn_first, self.btn_back, self.btn_fwd, self.btn_last):
            nav.addWidget(b)
        nav.addStretch(1)
        nav.addWidget(self.btn_takeback)
        nav.addWidget(self.btn_reset)
        self.turn_label = QLabel("White to move")
        self.turn_label.setObjectName("turn")
        fx = QGraphicsOpacityEffect(self.turn_label)
        self.turn_label.setGraphicsEffect(fx)
        self._turn_pulse = QPropertyAnimation(fx, b"opacity", self)  # "Bot is thinking" breathes
        self._turn_pulse.setDuration(1200)
        self._turn_pulse.setKeyValues([(0.0, 1.0), (0.5, 0.35), (1.0, 1.0)])
        self._turn_pulse.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._turn_pulse.setLoopCount(-1)
        self.chk_bot = QCheckBox("Play vs bot")
        self.chk_bot.setToolTip("The bot plays the side at the top of the board, always at full strength. "
                                "Flip the board to swap sides.")
        self.chk_bot.toggled.connect(lambda _on: self.refresh())
        turn_row = QHBoxLayout()
        turn_row.addWidget(self.turn_label)
        turn_row.addStretch(1)
        turn_row.addWidget(self.chk_bot)
        self.palette_widget = PiecePalette(piece_set=self.cfg.ui.piece_set)
        self.palette_widget.chosen.connect(self.on_palette_piece)
        self.palette_widget.setVisible(False)
        self.board_view.edit_piece = chess.Piece(chess.KING, chess.WHITE)
        board_col = QWidget()
        bl = QVBoxLayout(board_col)
        bl.setContentsMargins(SPACE(3), SPACE(3), SPACE(2), SPACE(2))
        bl.setSpacing(SPACE(1.5))
        bl.addWidget(self.board_view, 1)
        bl.addWidget(self.palette_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        bl.addLayout(turn_row)
        bl.addLayout(nav)

        divider = QFrame()
        divider.setObjectName("divider")

        # ---- pages
        self.pages = QStackedWidget()
        self.pages.addWidget(_scroll(self._page_analyse()))
        self.pages.addWidget(_scroll(self._page_review()))
        self.pages.addWidget(_scroll(self._page_sync()))
        self.pages.addWidget(self._page_games())
        self.pages.addWidget(self._page_coach())
        self.pages.addWidget(self._page_pro())
        self.side_panel = QWidget()
        sp = QVBoxLayout(self.side_panel)
        sp.setContentsMargins(SPACE(3), SPACE(2), SPACE(3), SPACE(2))
        sp.addWidget(self.pages)
        self.side_panel.setMinimumWidth(0)
        self.side_panel.setMaximumWidth(PANEL_WIDTH)
        self.side_panel.setFixedWidth(PANEL_WIDTH)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(board_col, 1)
        body.addWidget(divider)
        body.addWidget(self.side_panel)
        self._body = body
        self._divider = divider
        self._drawer = False  # narrow mode: side panel floats over the board
        self.side_panel.setAutoFillBackground(True)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(header)
        cl.addLayout(body, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Drag a piece to start, or paste a game from Chess.com / Lichess.")
        self.resize(1280, 820)
        self._update_arrow_button()
        self.apply_appearance()
        QGuiApplication.styleHints().accessibility().motionPreferenceChanged.connect(self.apply_appearance)
        QTimer.singleShot(0, self.refresh)

    def _page_analyse(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, SPACE(1), 0)
        lay.setSpacing(SPACE(1.5))

        # ---- GAME ANALYSIS card
        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        title = QLabel("GAME ANALYSIS")
        title.setObjectName("cardTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(title)
        tools = QHBoxLayout()
        tools.setContentsMargins(SPACE(1), SPACE(1), SPACE(1), SPACE(1))
        tools.addStretch(1)
        self.btn_flip = _button("", self.flip_board, "Flip the board (F)", name="toolbar", icon_name="refresh-cw")
        tools.addWidget(self.btn_flip)
        tools.addWidget(_button("", self.open_settings, "Settings", name="toolbar", icon_name="settings"))
        tools.addWidget(_button("", self.show_share_menu, "Share", name="toolbar", icon_name="share-2"))
        tools.addStretch(1)
        cl.addLayout(tools)
        src_row = QHBoxLayout()
        src_row.setContentsMargins(0, 0, 0, 0)
        src_row.setSpacing(0)
        src_lbl = QLabel("Load game from")
        src_lbl.setObjectName("cardCell")
        src_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.source = QComboBox()
        self.source.setObjectName("cardCombo")
        self.source.addItems(["PGN", "FEN", "Lichess link"])
        self.source.currentIndexChanged.connect(self._source_changed)
        src_row.addWidget(src_lbl, 1)
        src_row.addWidget(self.source, 1)
        cl.addLayout(src_row)
        self.import_text = QPlainTextEdit()
        self.import_text.setObjectName("cardText")
        self.import_text.setMinimumHeight(SPACE(14))
        self.import_text.setMaximumHeight(SPACE(18))
        cl.addWidget(self.import_text)
        self.btn_upload = _button("Upload PGN file", self.upload_pgn, "Open a .pgn file", name="cardButton",
                                  icon_name="upload")
        cl.addWidget(self.btn_upload)
        lay.addWidget(card)
        self.btn_analyse = _button("Analyse", self.analyse_clicked,
                                   "Load what you pasted (if anything) and grade every move from Blunder to Brilliant",
                                   name="analyse", icon_name="scan-search", icon_color=PALETTE.cream)
        lay.addWidget(self.btn_analyse)
        self._source_changed(0)

        # ---- live engine
        lay.addWidget(heading("Evaluation", "01"))
        self.eval_label = QLabel("–")
        self.eval_label.setObjectName("h1")
        self.depth_label = QLabel("")
        self.depth_label.setObjectName("caption")
        lay.addLayout(_row(self.eval_label, self.depth_label))
        lay.addWidget(heading("Top moves", "02"))
        self.top_moves = TopMovesView()
        self.top_moves.clicked.connect(self.play_line)
        lay.addWidget(self.top_moves)
        self.chk_arrows = QCheckBox("Arrows")
        self.chk_arrows.setChecked(self.cfg.overlay.show_arrows)
        self.chk_arrows.toggled.connect(lambda on: self.toggle_arrows() if on != self.cfg.overlay.show_arrows else None)
        self.chk_auto = QCheckBox("Auto")
        self.chk_auto.setToolTip("Calculate every position automatically")
        self.chk_auto.setChecked(self.cfg.ui.auto_analyse)
        self.chk_auto.toggled.connect(self.set_auto_analyse)
        self.think = QDoubleSpinBox()
        self.think.setRange(0.1, 60.0)
        self.think.setSingleStep(0.5)
        self.think.setSuffix(" s")
        self.think.setToolTip("Time to think per position")
        self.think.setValue(self.cfg.engine.time_limit_s or 2.0)
        self.think.valueChanged.connect(self.set_think_time)
        lay.addLayout(_row(self.chk_arrows, self.chk_auto, QLabel("Think"), self.think))
        self.btn_calc = _button("Calculate", lambda: self.analyse_current(force=True), "Analyse this position now",
                                icon_name="play")
        self.btn_best = _button("Play best move", self.play_best, "Play the engine's top move on the board (Space)",
                                name="primary")
        bt = QHBoxLayout()
        bt.addWidget(self.btn_calc)
        bt.addWidget(self.btn_best, 1)
        lay.addLayout(bt)

        lay.addWidget(heading("Moves", "03"))
        self.opening_label = QLabel("")  # the opening being played, from the bundled book
        self.opening_label.setObjectName("caption")
        self.opening_label.setWordWrap(True)
        lay.addWidget(self.opening_label)
        self.move_list = MoveListView()
        self.move_list.jump.connect(self.go_to)
        lay.addWidget(self.move_list)

        # ---- set up position (folded away by default)
        self.btn_setup = _button("Set up position", self._toggle_setup, "Start position, empty board, side to move, castling",
                                 name="fold", checkable=True, icon_name="square-pen")
        lay.addWidget(self.btn_setup)
        self.setup_box = QWidget()
        sl = QVBoxLayout(self.setup_box)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(SPACE(1))
        self.btn_start = _button("Start pos", self.reset_board, "Standard starting position")
        self.btn_clear = _button("Clear", self.clear_board, "Empty board to set up any position")
        self.btn_edit = _button("Edit", self.set_edit_mode, "Place or remove pieces", checkable=True,
                                icon_name="pencil")
        self.btn_setfen = _button("Set FEN", self.load_from_field, "Load the FEN typed below")
        pos_row = QHBoxLayout()
        pos_row.setSpacing(SPACE(0.75))
        for w in (self.btn_start, self.btn_clear, self.btn_edit, self.btn_setfen):
            pos_row.addWidget(w)
        sl.addLayout(pos_row)
        self.fen_edit = QLineEdit()
        self.fen_edit.setPlaceholderText("FEN of the position (press Enter to load)")
        self.fen_edit.returnPressed.connect(self.load_from_field)
        sl.addWidget(self.fen_edit)
        self.rb_white = QRadioButton("White to move")
        self.rb_black = QRadioButton("Black to move")
        self.side_group = QButtonGroup(self)
        self.side_group.addButton(self.rb_white, 0)
        self.side_group.addButton(self.rb_black, 1)
        self.side_group.idClicked.connect(self.on_side_changed)
        sl.addLayout(_row(self.rb_white, self.rb_black))
        self.chk_castle = [QCheckBox(t) for t in ("White O-O", "White O-O-O", "Black O-O", "Black O-O-O")]
        cg = QGridLayout()
        cg.setHorizontalSpacing(SPACE(2))
        for i, c in enumerate(self.chk_castle):
            c.toggled.connect(self.on_castling_changed)
            cg.addWidget(c, i // 2, i % 2)
        sl.addLayout(cg)
        self.setup_box.setVisible(False)
        lay.addWidget(self.setup_box)
        self.problem_label = QLabel("")
        self.problem_label.setObjectName("problem")
        self.problem_label.setWordWrap(True)
        lay.addWidget(self.problem_label)
        lay.addStretch(1)
        return page

    def _toggle_setup(self, on: bool) -> None:
        self.setup_box.setVisible(bool(on))
        if on:
            self._reveal(self.setup_box)

    def _reduce_motion(self) -> bool:
        hints = QGuiApplication.styleHints().accessibility()
        return self.cfg.ui.reduce_motion or hints.motionPreference() == Qt.MotionPreference.ReducedMotion

    def _reveal(self, w: QWidget) -> None:
        """Fade a panel in with an 8 px rise (opacity and position only), 200 ms."""
        if self._reduce_motion() or not w.isVisible():
            return
        if w.parentWidget() is not None and w.parentWidget().layout() is not None:
            w.parentWidget().layout().activate()  # final position first
        fx = QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(fx)
        group = QParallelAnimationGroup(w)
        for target, prop, start, end in ((fx, b"opacity", 0.0, 1.0), (w, b"pos", w.pos() + QPoint(0, 8), w.pos())):
            a = QPropertyAnimation(target, prop, group)
            a.setDuration(200)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            a.setStartValue(start)
            a.setEndValue(end)
            group.addAnimation(a)
        group.finished.connect(lambda: w.setGraphicsEffect(None))
        group.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def _source_changed(self, idx: int) -> None:
        hints = ["Paste PGN…  (Chess.com: Share → PGN → Copy.  Lichess: Share & export)",
                 "Paste FEN…  e.g. r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
                 "Paste a Lichess game link…  e.g. https://lichess.org/abcd1234"]
        self.import_text.setPlaceholderText(hints[idx])
        self.btn_upload.setVisible(idx == 0)

    def _page_review(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, SPACE(1), 0)
        lay.setSpacing(SPACE(1.5))
        lay.addWidget(heading("Game review", "01"))
        self.btn_review = _button("Review game", self.start_review, "Grade every move from Blunder to Brilliant",
                                  name="primary")
        self.btn_review_cancel = _button("Cancel", self.cancel_review)
        self.btn_review_cancel.setEnabled(False)
        self.review_progress = QProgressBar()
        self.review_progress.setTextVisible(False)
        row = QHBoxLayout()
        row.addWidget(self.btn_review)
        row.addWidget(self.btn_review_cancel)
        row.addWidget(self.review_progress, 1)
        lay.addLayout(row)
        self.summary_cards = SummaryCards()
        lay.addWidget(self.summary_cards)
        self.review_summary = QLabel("")
        self.review_summary.setObjectName("caption")
        self.review_summary.setWordWrap(True)
        lay.addWidget(self.review_summary)
        lay.addWidget(hrule())
        lay.addWidget(heading("Move by move", "02"))
        self.review_table = ReviewTable()
        self.review_table.setMinimumHeight(SPACE(40))
        self.review_table.cellClicked.connect(lambda r, _c: self.go_to(r + 1))
        lay.addWidget(self.review_table, 1)
        note = QLabel("Brilliant and Great are this app's own heuristics, not Chess.com's or Lichess's. "
                      "Ratings are rough estimates from average centipawn loss.")
        note.setObjectName("caption")
        note.setWordWrap(True)
        lay.addWidget(note)
        return page

    def _page_games(self) -> QWidget:
        from chessvision.config import library_path_for, save_config
        from chessvision.library.store import LibraryError, open_library
        from chessvision.sources.chesscom import ChessCom
        from chessvision.ui.library_view import LibraryView

        from chessvision.pro import keys
        from chessvision.pro.entitlement import Entitlements

        self.ent = Entitlements.from_token(self.cfg.pro.licence, keys.PUBLIC_KEY, sales_open=keys.SALES_OPEN)
        try:
            library = open_library(library_path_for(self.cfg))
        except LibraryError:
            log.exception("game library unavailable")
            library = None
        lc = self.cfg.library
        self.games_view = LibraryView(library, ChessCom(timeout=lc.timeout_s), lc.chesscom_username, lc.page_size,
                                      ent=lambda: self.ent)
        self.games_view.open_game.connect(lambda pgn: self._import_text(pgn, review_after=True))

        def remember(name: str) -> None:
            if lc.chesscom_username != name:
                lc.chesscom_username = name
                save_config(self.cfg, getattr(self, "cfg_path", None))
        self.games_view.username_changed.connect(remember)
        self._library = library
        return self.games_view

    def _page_coach(self) -> QWidget:
        from chessvision.analysis.review import engine_analyser
        from chessvision.coach.ai import ask
        from chessvision.coach.batch import analyse_games
        from chessvision.config import save_config
        from chessvision.engine.discovery import find_stockfish
        from chessvision.ui.coach_view import CoachView

        cfg = self.cfg

        def run_batch(games, progress, cancel):  # type: ignore[no-untyped-def]  # worker thread, no widgets
            path = find_stockfish(cfg.engine.path)
            if path is None or self._library is None:
                raise RuntimeError("Stockfish not found: set it in Settings → Engine.")
            with engine_analyser(str(path), cfg.coach.batch_depth, None, cfg.engine.threads, cfg.engine.hash_mb) as an:
                return analyse_games(self._library, games, an, cfg.analysis, progress, cancel, ent=self.ent)

        self.coach_view = CoachView(self._library, lambda: cfg.library.chesscom_username, run_batch,
                                    cfg.coach.persona, cfg.coach.games, ent=lambda: self.ent,
                                    ai=(lambda persona, items: ask(cfg.coach.ai_url, cfg.pro.licence, persona, items))
                                    if cfg.coach.ai_url else None)
        self.coach_view.practise.connect(self._start_practice)

        def remember(persona_id: str) -> None:
            cfg.coach.persona = persona_id
            save_config(cfg, getattr(self, "cfg_path", None))
        self.coach_view.persona_changed.connect(remember)
        return self.coach_view

    def _page_pro(self) -> QWidget:
        from chessvision.config import save_config
        from chessvision.pro import keys
        from chessvision.pro.entitlement import Entitlements
        from chessvision.ui.pro_view import ProView

        view = ProView(lambda: self.ent, keys.PUBLIC_KEY, keys.SALES_OPEN, keys.BUY_URL)

        def activated(token: str) -> None:
            self.cfg.pro.licence = token
            save_config(self.cfg, getattr(self, "cfg_path", None))
            self.ent = Entitlements.from_token(token, keys.PUBLIC_KEY, sales_open=keys.SALES_OPEN)
            self.coach_view.refresh_coaches()
        view.activated.connect(activated)
        return _scroll(view)

    def _page_sync(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, SPACE(1), 0)
        lay.setSpacing(SPACE(1.5))
        lay.addWidget(heading("Screen sync", "01"))
        banner = QLabel("⚠ " + FAIR_PLAY_NOTICE)
        banner.setWordWrap(True)
        banner.setStyleSheet(f"background:{PALETTE.cream_deep}; border:1px solid {PALETTE.espresso};"
                             f"border-radius:{SPACE.radius}px; padding:{SPACE(1)}px;")
        lay.addWidget(banner)
        self.btn_sync = _button("▶ Start screen sync", self.toggle_sync, name="primary")
        self.btn_arrows = _button("", self.toggle_arrows)
        self.btn_calibrate = _button("⌖ Calibrate board region", self.calibrate_region)
        self.btn_corners = _button("Adjust corners…", self.adjust_corners)
        self.btn_pieces = _button("Capture piece set", self.capture_piece_set,
                                  "Set up the starting position on the site first")
        self.color = QComboBox()
        self.color.addItems(["I play White", "I play Black"])
        self.color.setCurrentIndex(0 if self.cfg.board.player_color == "white" else 1)
        self.color.currentIndexChanged.connect(self.set_player_color)
        self.turn = QComboBox()
        self.turn.addItems(["White to move", "Black to move"])
        self.turn.setToolTip("Side to move when tracking starts mid-game (before the first move).")
        self.turn.currentIndexChanged.connect(self.set_turn)
        self.btn_new = _button("New game", self.new_game)
        self.btn_labels = _button("Label samples…", self.open_label_tool)
        grid = QGridLayout()
        grid.setSpacing(SPACE(1))
        for i, w in enumerate([self.btn_sync, self.btn_arrows, self.btn_calibrate, self.btn_corners,
                               self.btn_pieces, self.color, self.turn, self.btn_new, self.btn_labels]):
            grid.addWidget(w, i // 2, i % 2)
        lay.addLayout(grid)
        status = QGroupBox("Status")
        sl = QVBoxLayout(status)
        self.ind_capture, self.ind_engine, self.ind_board, self.ind_conf = (QLabel() for _ in range(4))
        for w in (self.ind_capture, self.ind_engine, self.ind_board, self.ind_conf):
            sl.addWidget(w)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setObjectName("caption")
        sl.addWidget(self.message)
        lay.addWidget(status)
        lay.addWidget(heading("Detected position", "02"))
        hint = QLabel("Click a square to correct it; corrections train recognition.")
        hint.setObjectName("caption")
        lay.addWidget(hint)
        self.preview = BoardPreview()
        self.preview.setMinimumSize(SPACE(30), SPACE(30))
        self.preview.threshold = self.cfg.recognition.min_square_confidence
        self.preview.corrected.connect(self.correct_square)
        lay.addWidget(self.preview)
        lay.addStretch(1)
        return page

    # ================================================================ navigation / panel
    def set_page(self, index: int) -> None:
        changed = index != self.pages.currentIndex()
        self.pages.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        if changed:
            self._reveal(self.pages.currentWidget())
        if self._drawer and not self.side_panel.isVisible():
            self.toggle_side_panel()

    DRAWER_BELOW = 1000  # window width (px) under which the side panel becomes a drawer

    def _set_drawer_mode(self, drawer: bool) -> None:
        if drawer == self._drawer:
            return
        self._drawer = drawer
        central = self.centralWidget()
        if drawer:
            self._body.removeWidget(self.side_panel)
            self._divider.hide()
            self.side_panel.setParent(central)
            self.side_panel.setFixedWidth(PANEL_WIDTH)
            self.side_panel.setStyleSheet(f"#sidePanel {{ border-left: 1px solid {PALETTE.espresso}; }}")
            self.side_panel.hide()
        else:
            self.side_panel.setStyleSheet("")
            self._body.addWidget(self.side_panel)
            self._divider.show()
            self.side_panel.setFixedWidth(PANEL_WIDTH)
            self.side_panel.show()

    def _drawer_rect(self, open_: bool):  # type: ignore[no-untyped-def]
        from PyQt6.QtCore import QRect

        central = self.centralWidget()
        top = self.centralWidget().layout().itemAt(0).widget().height()  # header
        h = central.height() - top
        x = central.width() - PANEL_WIDTH if open_ else central.width()
        return QRect(x, top, PANEL_WIDTH, h)

    def toggle_side_panel(self) -> None:
        if not self._drawer:
            # Wide window: just show/hide the column.
            self.side_panel.setVisible(not self.side_panel.isVisible())
            self._divider.setVisible(self.side_panel.isVisible())
            return
        opening = not self.side_panel.isVisible()
        self.side_panel.setObjectName("sidePanel")
        self.side_panel.show()
        self.side_panel.raise_()
        self.side_panel.setGeometry(self._drawer_rect(not opening))
        anim = QPropertyAnimation(self.side_panel, b"pos", self)  # position only; the size stays put
        anim.setDuration(0 if self._reduce_motion() else 240)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(self._drawer_rect(not opening).topLeft())
        anim.setEndValue(self._drawer_rect(opening).topLeft())
        if not opening:
            anim.finished.connect(self.side_panel.hide)
        anim.start()
        self._panel_anim = anim

    def resizeEvent(self, e) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        super().resizeEvent(e)  # type: ignore[misc]
        if not self._drawer:
            # The side-by-side layout can't get narrower than this; switch to the drawer
            # a little before reaching it, whatever the fonts and DPI make it.
            self._wide_min = self.minimumSizeHint().width()
        threshold = max(self.DRAWER_BELOW, getattr(self, "_wide_min", 0) + 40)
        self._set_drawer_mode(self.width() < threshold)
        if self._drawer and self.side_panel.isVisible():
            self.side_panel.setGeometry(self._drawer_rect(True))

    def keyPressEvent(self, e: QKeyEvent) -> None:  # noqa: N802
        if isinstance(self.focusWidget(), (QLineEdit, QPlainTextEdit)):
            super().keyPressEvent(e)  # type: ignore[misc]
            return
        key, mods = e.key(), e.modifiers()
        if key == Qt.Key.Key_Left:
            self.go_back()
        elif key == Qt.Key.Key_Right:
            self.go_forward()
        elif key == Qt.Key.Key_Home:
            self.go_start()
        elif key == Qt.Key.Key_End:
            self.go_end()
        elif key == Qt.Key.Key_Z and mods & Qt.KeyboardModifier.ControlModifier:
            self.take_back()
        elif key == Qt.Key.Key_F:
            self.flip_board()
        elif key == Qt.Key.Key_Space:
            self.play_best()
        else:
            super().keyPressEvent(e)  # type: ignore[misc]

    # ================================================================ board state
    def _sync_running(self) -> bool:
        return self.loop is not None and self.loop.running

    def _bot_turn(self) -> bool:
        """The bot (on, playing the side at the top) is to move at the end of a playable game."""
        g = self.game
        bot_color = chess.BLACK if self.board_view.white_bottom else chess.WHITE
        return (self.chk_bot.isChecked() and g.at_end and g.board.turn == bot_color and not g.problems()
                and not self._sync_running() and not self.board_view.edit_mode
                and terminal_score(g.board) is None)

    def _engine_ok(self) -> bool:
        return self.engine is not None and self.engine.status not in (EngineStatus.CRASHED, EngineStatus.MISSING)

    def _maybe_bot_move(self) -> None:
        if self._bot_request is None and self._engine_ok() and not self.board_view.busy and self._bot_turn():
            # Fixed think time, one line, full strength: the bot plays Stockfish's top move.
            self._bot_request = self.engine.submit(
                self.game.board, chess.engine.Limit(time=self.cfg.engine.bot_think_s), 1)
        self._update_turn_label()

    def _update_turn_label(self) -> None:
        board, side = self.game.board, ("White" if self.game.board.turn == chess.WHITE else "Black")
        outcome = board.outcome(claim_draw=False)
        thinking = self._bot_request is not None
        if outcome is not None:
            text = (f"Checkmate · {'White' if outcome.winner else 'Black'} wins" if outcome.winner is not None
                    else "Draw")
        elif self.board_view.edit_mode:
            text = "Setting up the position"
        elif thinking:
            text = "Bot is thinking…"
        elif self._bot_turn():
            text = f"Bot to move ({side})" + ("" if self._engine_ok() else ": the engine isn't running (Settings → Engine)")
        elif self.chk_bot.isChecked():
            text = f"Your move ({side})"
        else:
            text = f"{side} to move"
        self.turn_label.setText(text)
        if thinking and not self._reduce_motion():
            if self._turn_pulse.state() != QAbstractAnimation.State.Running:
                self._turn_pulse.start()
        else:
            self._turn_pulse.stop()
            self.turn_label.graphicsEffect().setOpacity(1.0)

    def refresh(self, animate: chess.Move | None = None, reverse: bool = False, bot: bool = False) -> None:
        g = self.game
        board = g.board
        self._bot_request = None
        self.board_view.interactive = not self._sync_running() and not self._bot_turn()
        self.board_view.set_board(board, g.last_move, animate, reverse, bot)
        if not self.fen_edit.hasFocus():
            self.fen_edit.setText(board.fen())
        for w in (self.rb_white, self.rb_black, *self.chk_castle):
            w.blockSignals(True)
        (self.rb_white if board.turn == chess.WHITE else self.rb_black).setChecked(True)
        for box, flag, ok in zip(self.chk_castle, g.castling_flags(), g.castling_possible()):
            box.setChecked(flag)
            box.setEnabled(ok)
            box.setToolTip("" if ok else "Needs the king and this rook on their starting squares")
        for w in (self.rb_white, self.rb_black, *self.chk_castle):
            w.blockSignals(False)
        opening = self._book.name_for_game(board) if board.move_stack else None
        self.opening_label.setText(f"{opening.eco} · {opening.name}" if opening else "")
        problems = g.problems()
        self.problem_label.setText(" · ".join(problems))
        cats = None
        if self.review is not None and self._review_moves and g.moves[: len(self._review_moves)] == self._review_moves:
            cats = [r.category for r in self.review.rows]
        self.move_list.set_moves(g.san_list(), g.start, g.cursor, cats)
        self.btn_back.setEnabled(g.cursor > 0)
        self.btn_first.setEnabled(g.cursor > 0)
        self.btn_fwd.setEnabled(not g.at_end)
        self.btn_last.setEnabled(not g.at_end)
        self.btn_takeback.setEnabled(bool(g.moves))
        self._lines = []
        self.board_view.set_arrows([])
        if problems:
            self.top_moves.set_message("Can't analyse yet: " + problems[0] + ".")
            self.eval_label.setText("–")
            self.depth_label.setText("")
            self.board_view.set_score(None)
            if self.engine is not None:
                self.engine.cancel()
            return
        if cats and 0 < g.cursor <= len(cats):
            self.board_view.move_badge = cats[g.cursor - 1]
        self.analyse_current()
        self._maybe_bot_move()  # now if nothing animates, else when the board goes idle

    def analyse_current(self, force: bool = False) -> None:
        board = self.game.board
        if self.game.problems():
            return
        term = terminal_score(board)
        if term is not None:
            self.overlay.set_analysis([], term)
            self.board_view.set_score(term)
            self.eval_label.setText(format_score(term))
            self.depth_label.setText("game over")
            self.top_moves.set_message("Game over.")
            return
        if self.engine is None:
            self.top_moves.set_message("No engine yet: click Engine to set up Stockfish.")
            return
        if self._bot_turn():
            self.top_moves.set_message("The bot is to move.")
            return
        if not (force or self.cfg.ui.auto_analyse):
            self.top_moves.set_message("Press Calculate to analyse this position.")
            return
        self.overlay.clear_analysis()
        self.top_moves.set_message("Thinking…")
        self.engine.submit(board, make_limit(self.cfg.engine.depth, self.cfg.engine.time_limit_s),
                           max(3, self.cfg.engine.multipv))

    def _on_engine_update(self, u: AnalysisUpdate) -> None:
        board = self.game.board
        if u.fen != board.fen() or not u.lines:
            return
        if u.request_id == self._bot_request:
            if u.final and self._bot_turn():  # not if screen sync or edit mode started meanwhile
                move = u.lines[0].move  # always the top line: no randomness, no skill reduction
                if self.game.play(move):
                    self.refresh(animate=move, bot=True)
            return
        self._lines = u.lines
        best = u.lines[0].score
        self.overlay.set_analysis(u.lines, best)
        self.board_view.set_arrows([ln.move for ln in u.lines[:3]])
        self.board_view.set_score(best)
        self.eval_label.setText(format_score(best))
        self.depth_label.setText(f"depth {u.depth}" + ("" if u.final else " …"))
        self.top_moves.set_lines(board, u.lines, u.depth)

    # ================================================================ actions
    def on_board_move(self, move: chess.Move) -> None:
        if self._sync_running() or self._bot_turn():  # the bot's side is the bot's to move
            return
        practising = getattr(self, "coach_view", None) is not None and self.coach_view.practising is not None
        san = self.game.board.san(move) if practising and move in self.game.board.legal_moves else ""
        if self.game.play(move):
            self.refresh(animate=move)
            if practising:
                self.coach_view.check_move(san)
                self._end_practice()

    def _start_practice(self, fen: str) -> None:
        """Training: put the position on the board and hide every hint (arrows, engine lines) until the answer."""
        self._import_text(fen)
        self._practice_restore = (self.chk_arrows.isChecked(), self.chk_auto.isChecked())
        self.chk_arrows.setChecked(False)
        self.chk_auto.setChecked(False)

    def _end_practice(self) -> None:
        arrows, auto = getattr(self, "_practice_restore", (None, None))
        if arrows is not None:
            self.chk_arrows.setChecked(arrows)
            self.chk_auto.setChecked(auto)
        self._practice_restore = (None, None)

    def play_line(self, rank: int) -> None:
        if len(self._lines) >= rank:
            self.on_board_move(self._lines[rank - 1].move)

    def play_best(self) -> None:
        if self._bot_turn():
            self.info("The bot is to move.")
        elif self._lines:
            self.on_board_move(self._lines[0].move)
        else:
            self.analyse_current(force=True)
            self.info("Calculating… press again when the top moves appear.")

    def go_back(self) -> None:
        if self.game.cursor > 0:
            mv = self.game.moves[self.game.cursor - 1]
            self.game.back()
            self.refresh(animate=mv, reverse=True)

    def go_forward(self) -> None:
        if self.game.forward():
            self.refresh(animate=self.game.last_move)

    def go_start(self) -> None:
        self.game.goto(0)
        self.refresh()

    def go_end(self) -> None:
        self.game.goto(len(self.game.moves))
        self.refresh()

    def go_to(self, ply: int) -> None:
        self.game.goto(ply)
        self.refresh()

    def take_back(self) -> None:
        if not self.game.moves:
            return
        mv = self.game.moves[self.game.cursor - 1] if self.game.cursor else None
        if not self.game.undo():
            return
        if self._bot_turn() and self.game.cursor:
            # Playing the bot: take back its reply and your move, so it's your turn again.
            self.board_view.set_board(self.game.board, self.game.last_move, mv, reverse=True)
            mv = self.game.moves[self.game.cursor - 1]
            self.game.undo()
        self.refresh(animate=mv, reverse=True)

    def reset_board(self) -> None:
        self.btn_edit.setChecked(False)
        self.set_edit_mode(False)
        self.game.reset()
        self.review = None
        self._review_moves = []
        self.summary_cards.set_review(None)
        self.review_table.setRowCount(0)
        self.refresh()
        self.info("New game from the starting position.")

    def clear_board(self) -> None:
        self.game.clear()
        self.btn_edit.setChecked(True)
        self.set_edit_mode(True)
        self.refresh()
        self.info("Empty board: pick a piece below and click squares to place it.")

    def set_edit_mode(self, on: bool) -> None:
        self.board_view.edit_mode = bool(on)
        self.palette_widget.setVisible(bool(on))
        self.refresh()  # whose turn it is changes with edit mode: the bot pauses or carries on

    def on_palette_piece(self, piece: chess.Piece | None) -> None:
        self.board_view.edit_piece = piece

    def on_square_edited(self, square: int, piece: chess.Piece | None) -> None:
        self.game.put(square, piece)
        self.refresh()

    def on_side_changed(self, idx: int) -> None:
        self.game.set_turn(chess.WHITE if idx == 0 else chess.BLACK)
        self.refresh()

    def on_castling_changed(self, _checked: bool = False) -> None:
        self.game.set_castling(*(b.isChecked() for b in self.chk_castle))
        self.refresh()

    def set_auto_analyse(self, on: bool) -> None:
        self.cfg.ui.auto_analyse = bool(on)
        self.save()
        if on:
            self.analyse_current()
        elif self.engine is not None:
            self.engine.cancel()

    def set_think_time(self, value: float) -> None:
        self.cfg.engine.time_limit_s = float(value)
        self.save()
        self.analyse_current()

    # ================================================================ import
    def load_from_field(self) -> None:
        self._import_text(self.fen_edit.text())

    def _import_text(self, text: str, review_after: bool = False) -> None:
        from chessvision.game import LICHESS_URL

        is_download = bool(LICHESS_URL.search(text.strip())) and len(text.split()) == 1
        if not is_download:
            if self._finish_import(text, None) and review_after:
                self._review_if_game()
            return
        # Downloading: show the loading screen while the game arrives.
        from chessvision.gallery import gallery_dir_for, load_banner, load_pictures
        from chessvision.game import fetch_lichess_pgn
        from chessvision.ui.loading import LoadingDialog

        folder = gallery_dir_for(self.cfg.ui.gallery_dir)
        pics = load_pictures(folder)
        dlg = LoadingDialog(pics, load_banner(folder, pics), self)  # type: ignore[arg-type]
        dlg.panel.title, dlg.panel.subtitle = "IMPORTING", "FROM LICHESS"
        dlg.panel.set_status("Downloading the game…", None)
        if dlg.panel.cancel_button is not None:
            dlg.panel.cancel_button.hide()
        dlg.show()
        result: dict[str, object] = {}

        def work() -> None:
            try:
                m = LICHESS_URL.search(text.strip())
                assert m is not None
                result["pgn"] = fetch_lichess_pgn(m.group(1))
            except Exception as exc:  # noqa: BLE001
                result["error"] = exc

        th = threading.Thread(target=work, daemon=True)
        th.start()
        timer = QTimer(self)  # type: ignore[arg-type]

        def poll() -> None:
            if th.is_alive():
                return
            timer.stop()
            dlg.close()
            if "error" in result:
                self.info(str(result["error"]))
            elif self._finish_import(str(result["pgn"]), "Lichess game") and review_after:
                self._review_if_game()

        timer.timeout.connect(poll)
        timer.start(100)

    def _review_if_game(self) -> None:
        if self.game.moves:
            self.start_review()
        else:
            self.info("Position loaded: the engine is analysing it.")

    def _finish_import(self, text: str, label: str | None) -> bool:
        try:
            what = self.game.load_text(text)
        except ImportError_ as exc:
            self.info(str(exc))
            self.problem_label.setText(str(exc))
            return False
        self.btn_edit.setChecked(False)
        self.set_edit_mode(False)
        self.review = None
        self._review_moves = []
        self.summary_cards.set_review(None)
        self.fen_edit.clearFocus()
        self.refresh()
        players = " vs ".join(x for x in (self.game.headers.get("White"), self.game.headers.get("Black")) if x)
        self.info(f"Loaded {label or what}" + (f": {players}" if players else "") + ".")
        return True

    # ================================================================ game analysis card
    def analyse_clicked(self) -> None:
        text = self.import_text.toPlainText().strip()
        if text:
            self._import_text(text, review_after=True)
            return
        if self.game.moves:
            self.start_review()
        else:
            self.info("Paste a game above (or play some moves on the board), then press Analyse.")

    def upload_pgn(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open a PGN file", "", "PGN files (*.pgn);;All files (*)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            self.info(f"Couldn't open that file: {exc}")
            return
        self.source.setCurrentIndex(0)
        self.import_text.setPlainText(text)
        self.info("PGN loaded into the box: press Analyse.")

    def show_share_menu(self) -> None:
        menu = QMenu(self)  # type: ignore[arg-type]
        menu.addAction(icon("copy"), "Copy PGN", self._copy_pgn)
        menu.addAction(icon("copy"), "Copy FEN", lambda: self._copy(self.game.board.fen(), "FEN"))
        menu.addAction(icon("save"), "Save PGN file…", self.export_pgn)
        btn = self.sender() if isinstance(self.sender(), QWidget) else self.btn_share
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _copy(self, text: str, what: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.info(f"{what} copied to the clipboard.")

    def _copy_pgn(self) -> None:
        from chessvision.chesslogic.pgn_export import export_pgn

        board = self.game.full_board
        ann = self.review.annotations() if self.review and len(self.review.rows) == len(board.move_stack) else None
        self._copy(export_pgn(board, headers=self.game.headers, annotations=ann), "PGN")

    def open_settings(self) -> None:
        from chessvision.ui.settings_dialog import SettingsDialog

        def apply() -> None:
            self.apply_appearance()
            self.save()

        dlg = SettingsDialog(self.cfg, apply, self.engine_settings, self)  # type: ignore[arg-type]
        dlg.exec()

    def apply_appearance(self) -> None:
        ui = self.cfg.ui
        bv = self.board_view
        bv.theme = board_theme(ui.board_theme)
        bv.piece_set = ui.piece_set
        bv.show_coordinates = ui.show_coordinates
        bv.reduce_motion = self._reduce_motion()
        bv.show_arrows = self.cfg.overlay.show_arrows
        self.chk_arrows.blockSignals(True)
        self.chk_arrows.setChecked(self.cfg.overlay.show_arrows)
        self.chk_arrows.blockSignals(False)
        self.chk_auto.blockSignals(True)
        self.chk_auto.setChecked(ui.auto_analyse)
        self.chk_auto.blockSignals(False)
        self.overlay.set_config(self.cfg.overlay)
        if self.palette_widget.piece_set != ui.piece_set:
            self.palette_widget.set_piece_set(ui.piece_set)
        bv.update()

    # ================================================================ review hooks
    def _review_target(self) -> chess.Board:
        return self.game.full_board

    def _after_review(self) -> None:
        self._review_moves = list(self.game.moves)
        self.summary_cards.set_review(self.review)
        self.set_page(1)
        self.refresh()


__all__ = ["AnalyseBoardMixin", "Category"]
