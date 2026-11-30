"""Games screen: Chess.com history in the local library (works offline), synced on a worker thread."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)

from chessvision.library.store import Library, LibraryError, StoredGame
from chessvision.pro.entitlement import Entitlements, Feature
from chessvision.sources.base import GameSource, SourceError
from chessvision.sources.chesscom import UNOFFICIAL, valid_username
from chessvision.sources.sync import SyncResult, sync_user
from chessvision.ui.panels import heading
from chessvision.ui.theme import SPACE


class _Signals(QObject):  # worker thread -> GUI thread (queued)
    progress = pyqtSignal(int, int)
    done = pyqtSignal(object)


def _outcome(g: StoredGame, me: str) -> tuple[str, str, str]:
    """(opponent, colour, result word) from the player's side."""
    white = g.white.lower() == me
    opp = g.black if white else g.white
    won = g.result == ("1-0" if white else "0-1")
    word = "Draw" if g.result == "1/2-1/2" else ("Win" if won else "Loss" if g.result in ("1-0", "0-1") else "—")
    return opp, "White" if white else "Black", word


class LibraryView(QWidget):
    open_game = pyqtSignal(str)  # PGN of the game to analyse
    username_changed = pyqtSignal(str)

    def __init__(self, library: Library | None, source: GameSource, username: str = "", page_size: int = 200,
                 ent: Callable[[], Entitlements] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.library, self.source, self.page_size = library, source, page_size
        self.ent = ent or (lambda: Entitlements(None, sales_open=False))
        self._busy = False
        self._sig = _Signals()
        self._sig.progress.connect(self._on_progress)
        self._sig.done.connect(self._on_done)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, SPACE(1), 0)
        lay.setSpacing(SPACE(1.5))
        lay.addWidget(heading("Chess.com games", "04"))
        self.notice = QLabel(UNOFFICIAL)
        self.notice.setObjectName("caption")
        self.notice.setWordWrap(True)
        lay.addWidget(self.notice)
        row = QHBoxLayout()
        self.username = QLineEdit(username)
        self.username.setPlaceholderText("Your Chess.com username (no password needed)")
        self.username.returnPressed.connect(self.sync)
        self.sync_btn = QPushButton("Sync")
        self.sync_btn.setToolTip("Download your public games (needs internet). Saved games stay available offline.")
        self.sync_btn.clicked.connect(self.sync)
        row.addWidget(self.username, 1)
        row.addWidget(self.sync_btn)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setObjectName("caption")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Date", "Opponent", "Result", "Type"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.doubleClicked.connect(lambda _i: self._analyse())
        lay.addWidget(self.table, 1)
        pager = QHBoxLayout()
        self.newer = QPushButton("‹ Newer")
        self.older = QPushButton("Older ›")
        self.page_label = QLabel("")
        self.page_label.setObjectName("caption")
        self.newer.clicked.connect(lambda: self._page(-1))
        self.older.clicked.connect(lambda: self._page(1))
        pager.addWidget(self.newer)
        pager.addWidget(self.page_label, 1)
        pager.addWidget(self.older)
        lay.addLayout(pager)
        self._offset = 0
        self.analyse = QPushButton("Analyse this game")
        self.analyse.clicked.connect(self._analyse)
        lay.addWidget(self.analyse)
        self._games: list[StoredGame] = []
        if library is None:
            self.status.setText("The game library could not be opened; see the log. Analysis still works.")
            self.sync_btn.setEnabled(False)
        self.refresh()

    # ---------------------------------------------------------------- data
    def refresh(self) -> None:
        user = self.username.text().strip().lower()
        if self.library is None or not user:
            self._fill([])
            self.page_label.setText("")
            self.newer.setEnabled(False)
            self.older.setEnabled(False)
            return
        try:
            total = self.library.count(user)
            self._offset = max(0, min(self._offset, (total - 1) // self.page_size * self.page_size))
            self._fill(self.library.games(user, limit=self.page_size, offset=self._offset))
        except LibraryError as exc:
            self.status.setText(f"Library error: {exc}")
            return
        shown = self.table.rowCount()
        self.page_label.setText(f"Games {self._offset + 1}–{self._offset + shown} of {total}" if total else "")
        self.newer.setEnabled(self._offset > 0)
        self.older.setEnabled(self._offset + shown < total)
        if total and not self.status.text():
            self.status.setText(f"{total} saved games (available offline).")

    def _fill(self, games: list[StoredGame]) -> None:
        me = self.username.text().strip().lower()
        self._games = games
        self.table.setRowCount(len(games))
        for r, g in enumerate(games):
            opp, colour, word = _outcome(g, me)
            cells = (time.strftime("%Y-%m-%d", time.localtime(g.end_time)), opp, f"{word} ({colour})", g.time_class)
            for c, text in enumerate(cells):
                self.table.setItem(r, c, QTableWidgetItem(text))

    def _page(self, step: int) -> None:
        self._offset = max(0, self._offset + step * self.page_size)
        self.refresh()

    def _analyse(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self._games):
            self.open_game.emit(self._games[row].pgn)

    # ---------------------------------------------------------------- sync
    def sync(self) -> None:
        name = self.username.text().strip()
        if self._busy or self.library is None:
            return
        if not valid_username(name):
            self.status.setText("A Chess.com username has 3 to 25 letters, digits, _ or -.")
            return
        ent = self.ent()
        if not ent.allows(Feature.CHESSCOM_SYNC):
            self.status.setText("Chess.com sync is part of Ihatechess Pro (see the Pro section). "
                                "Games you already saved stay available.")
            return
        self.username_changed.emit(name)
        self._busy = True
        self.sync_btn.setEnabled(False)
        self.status.setText("Syncing with Chess.com…")
        lib, src, sig = self.library, self.source, self._sig
        def work() -> None:
            try:
                sig.done.emit(sync_user(src, lib, name, progress=sig.progress.emit, ent=ent))
            except Exception as exc:  # noqa: BLE001 - reported in the status line; the button must come back
                sig.done.emit(exc)
        threading.Thread(target=work, daemon=True, name="chesscom-sync").start()

    def _on_progress(self, done: int, total: int) -> None:
        self.status.setText(f"Syncing with Chess.com… month {done} of {total}")

    def _on_done(self, res: SyncResult | Exception) -> None:
        self._busy = False
        self.sync_btn.setEnabled(True)
        self._offset = 0
        if isinstance(res, Exception):
            self.status.setText(f"Sync stopped: {res}. Your saved games are still here.")
            self.refresh()
            return
        self.status.setText("")
        self.refresh()
        total = self.table.rowCount() if self.library is None else self.library.count(self.username.text().strip().lower())
        msg = f"{res.new} new, {total} saved games (available offline)."
        if res.skipped:
            msg += f" {res.skipped} skipped (variants or no moves)."
        if isinstance(res.error, SourceError):
            msg = f"{res.error} {msg}"
        self.status.setText(msg)
