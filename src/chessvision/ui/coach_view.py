"""Coach screen: explanations for the game on the board, a report from your saved games, and training."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

import chess
from PyQt6.QtCore import QObject, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QListWidget, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from chessvision.analysis.review import GameReview
from chessvision.coach.insights import GameFacts, profile
from chessvision.coach.moments import find_moments
from chessvision.coach.narrator import explain, facts, prioritise
from chessvision.coach.personas import PERSONAS, Persona
from chessvision.coach.reports import build_report, load_reports, save_report
from chessvision.coach.training import Exercise, plan
from chessvision.library.store import Library, StoredGame
from chessvision.pro.entitlement import Entitlements, Feature
from chessvision.ui.panels import heading
from chessvision.ui.theme import PALETTE, SPACE

Batch = Callable[[list[StoredGame], Callable[[int, int], None], threading.Event], list[GameFacts]]
SHOWN_MOMENTS = 5  # explanations shown for the game on the board


class TrendChart(QWidget):
    """Accuracy per month as bars (oldest left)."""

    def __init__(self) -> None:
        super().__init__()
        self.points: list[tuple[str, float]] = []
        self.setMinimumHeight(SPACE(12))

    def set_points(self, points: list[tuple[str, float]]) -> None:
        self.points = points
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        if not self.points:
            return
        p = QPainter(self)
        w, h, n = self.width(), self.height() - SPACE(2.5), len(self.points)
        bw = w / n
        for i, (label, acc) in enumerate(self.points):
            bar = max(2.0, h * acc / 100)
            p.fillRect(QRectF(i * bw + 3, h - bar, bw - 6, bar), QColor(PALETTE.espresso))
            p.setPen(QColor(PALETTE.espresso))
            p.drawText(QRectF(i * bw, h, bw, SPACE(2.5)), Qt.AlignmentFlag.AlignCenter, f"{label[2:]} {acc:.0f}%")
        p.end()


class _Signals(QObject):
    progress = pyqtSignal(int, int)
    done = pyqtSignal(object)
    ai_done = pyqtSignal(object)


class CoachView(QWidget):
    practise = pyqtSignal(str)  # FEN to put on the board

    persona_changed = pyqtSignal(str)

    def __init__(self, library: Library | None, username: Callable[[], str], run_batch: Batch,
                 persona_id: str = "pip", games: int = 20, ent: Callable[[], Entitlements] | None = None,
                 ai: Callable[[str, list[str]], str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ai = ai
        self.ent = ent or (lambda: Entitlements(None, sales_open=False))
        self.library, self.username, self.run_batch = library, username, run_batch
        self._game: tuple[chess.Board, GameReview] | None = None
        self._exercises: list[Exercise] = []
        self.practising: Exercise | None = None
        self._cancel = threading.Event()
        self._sig = _Signals()
        self._sig.progress.connect(lambda d, t: self.status.setText(f"Analysing your games… {d} of {t}"))
        self._sig.done.connect(self._on_batch)
        self._sig.ai_done.connect(self._on_ai)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, SPACE(1), 0)
        lay.setSpacing(SPACE(1.5))
        lay.addWidget(heading("Coach", "05"))
        offline = QLabel("Works offline: Stockfish on your PC finds the mistakes, the coach explains them.")
        offline.setObjectName("caption")
        offline.setWordWrap(True)
        lay.addWidget(offline)
        self.coach = QComboBox()
        self._personas: list[Persona] = []
        self.refresh_coaches(persona_id)
        self.coach.currentIndexChanged.connect(lambda _i: (self._explain(), self.persona_changed.emit(self.persona.id)))
        lay.addWidget(self.coach)
        self.explanation = QPlainTextEdit()
        self.explanation.setReadOnly(True)
        self.explanation.setPlaceholderText("Review a game (Review section), and the coach explains its mistakes here.")
        lay.addWidget(self.explanation, 1)
        self.ask_ai = QPushButton("Ask the AI coach (online)")
        self.ask_ai.setToolTip("Sends only the mistakes found above and the coach's name to the Ihatechess server.")
        self.ask_ai.clicked.connect(self._ask_ai)
        self.ask_ai.setEnabled(False)
        self.ask_ai.setVisible(ai is not None)  # hidden until an AI server is set up (coach.ai_url)
        lay.addWidget(self.ask_ai)
        row = QHBoxLayout()
        self.games_count = QSpinBox()
        self.games_count.setRange(1, 500)
        self.games_count.setValue(games)
        self.games_count.setSuffix(" games")
        self.analyse_btn = QPushButton("Analyse my recent games")
        self.analyse_btn.clicked.connect(self.analyse_games)
        row.addWidget(self.games_count)
        row.addWidget(self.analyse_btn, 1)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setObjectName("caption")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.chart = TrendChart()
        lay.addWidget(self.chart)
        self.saved = QComboBox()
        self.saved.setToolTip("Reports you saved earlier (kept on your PC, available offline)")
        self.saved.currentIndexChanged.connect(self._show_saved)
        lay.addWidget(self.saved)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        lay.addWidget(self.report, 1)
        self.training = QListWidget()
        lay.addWidget(self.training)
        self.practise_btn = QPushButton("Practise this position")
        self.practise_btn.clicked.connect(self._practise)
        lay.addWidget(self.practise_btn)
        self.load_saved()

    def refresh_coaches(self, keep: str = "") -> None:
        """List the coaches this copy may use (after activating Pro, call again)."""
        keep = keep or (self.persona.id if self._personas else "pip")
        ent = self.ent()
        self._personas = [p for p in PERSONAS if p.polished and ent.coach_allowed(p.id)]
        self.coach.blockSignals(True)
        self.coach.clear()
        for p in self._personas:
            self.coach.addItem(f"{p.glyph}  {p.name}: {p.focus_text}")
        ids = [p.id for p in self._personas]
        self.coach.setCurrentIndex(ids.index(keep) if keep in ids else 0)
        self.coach.blockSignals(False)

    @property
    def persona(self) -> Persona:
        return self._personas[max(0, self.coach.currentIndex())]

    # ---------------------------------------------------------------- the game on the board
    def set_game(self, board: chess.Board, review: GameReview) -> None:
        self._game = (board, review)
        self._explain()

    def _explain(self) -> None:
        if self._game is None:
            return
        moments = prioritise(find_moments(self._game[0], self._game[1].rows), self.persona)
        self._moments = moments[:SHOWN_MOMENTS]
        self.ask_ai.setEnabled(bool(moments) and self.ai is not None)
        if not moments:
            self.explanation.setPlainText(f"{self.persona.name}: no real mistakes in this game. Well played!")
            return
        parts = [f"{'White' if m.mover == chess.WHITE else 'Black'}: {explain(m, self.persona)}"
                 for m in moments[:SHOWN_MOMENTS]]
        self.explanation.setPlainText(f"Coach {self.persona.name}\n\n" + "\n\n".join(parts))

    def _ask_ai(self) -> None:
        if not self.ent().allows(Feature.AI_COACH):
            self.status.setText("The AI coach is part of Ihatechess Pro (see the Pro section).")
            return
        if self.ai is None or not getattr(self, "_moments", None):
            return
        self.ask_ai.setEnabled(False)
        self.status.setText(f"Asking {self.persona.name}…")
        ai, persona, sig = self.ai, self.persona.id, self._sig
        items = [facts(m) for m in self._moments]

        def work() -> None:
            try:
                sig.ai_done.emit(ai(persona, items))
            except Exception as exc:  # noqa: BLE001 - shown in the status line
                sig.ai_done.emit(exc)
        threading.Thread(target=work, daemon=True, name="ai-coach").start()

    def _on_ai(self, result: object) -> None:
        self.ask_ai.setEnabled(True)
        if isinstance(result, Exception):
            self.status.setText(str(result))
            return
        self.status.setText("")
        self.explanation.appendPlainText(f"\n{self.persona.name} (AI coach):\n{result}")

    # ---------------------------------------------------------------- your games
    def analyse_games(self) -> None:
        if not self.ent().allows(Feature.LONG_TERM_INSIGHTS):
            self.status.setText("Reports across your games are part of Ihatechess Pro (see the Pro section). "
                                "Explanations for the game on the board stay free.")
            return
        user = self.username().strip().lower()
        games = self.library.games(user, limit=self.games_count.value()) if self.library and user else []
        if not games:
            self.status.setText("No saved games yet: sync your Chess.com games in the Games section first.")
            return
        self.analyse_btn.setEnabled(False)
        self._cancel = threading.Event()
        sig, run, cancel = self._sig, self.run_batch, self._cancel
        self.status.setText(f"Analysing your games… 0 of {len(games)}")

        def work() -> None:
            try:
                sig.done.emit(run(games, sig.progress.emit, cancel))
            except Exception as exc:  # noqa: BLE001 - shown to the user, logged by the caller
                sig.done.emit(exc)
        threading.Thread(target=work, daemon=True, name="coach-batch").start()

    def _on_batch(self, result: object) -> None:
        self.analyse_btn.setEnabled(True)
        if isinstance(result, Exception):
            self.status.setText(f"Analysis stopped: {result}")
            return
        facts: list[GameFacts] = result  # type: ignore[assignment]
        prof = profile(facts)
        self._exercises = plan(facts)
        text = build_report(self.username(), prof, self.persona, self._exercises)
        self.report.setPlainText(text)
        self.chart.set_points(prof.trend)
        self.training.clear()
        self.training.addItems([e.prompt for e in self._exercises])
        if self.library is not None:
            save_report(self.library, self.username(), self.persona.id, text)
            self.load_saved()
        self.status.setText(f"Report saved ({prof.games} games). It stays available offline.")

    def load_saved(self) -> None:
        """Fill the list of saved reports (newest first) and show the newest."""
        from chessvision.coach.personas import PERSONAS as ALL

        names = {p.id: p.name for p in ALL}
        self._saved = load_reports(self.library, self.username()) if self.library and self.username() else []
        self.saved.blockSignals(True)
        self.saved.clear()
        for created, persona, _text in self._saved:
            self.saved.addItem(f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(created))} · {names.get(persona, persona)}")
        self.saved.setVisible(bool(self._saved))
        self.saved.blockSignals(False)
        self._show_saved(0)

    def _show_saved(self, index: int) -> None:
        if 0 <= index < len(getattr(self, "_saved", [])):
            self.report.setPlainText(self._saved[index][2])

    def check_move(self, san: str) -> bool:
        """The player's answer to the position being practised; says right or wrong. True if right."""
        ex, self.practising = self.practising, None
        if ex is None:
            return False
        if san == ex.solution:
            self.status.setText(f"Correct! {san} was the move. Pick another position to keep training.")
            return True
        self.status.setText(f"Not quite: you played {san}; the move was {ex.solution}. Try the next one.")
        return False

    def _practise(self) -> None:
        row = self.training.currentRow()
        if 0 <= row < len(self._exercises):
            self.practising = self._exercises[row]
            self.status.setText(f"{self.practising.prompt} Play your move on the board (arrows are hidden).")
            self.practise.emit(self._exercises[row].fen)
