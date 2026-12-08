"""Pro screen: Free vs Pro, the current status, licence activation and (once sales open) a buy link."""

from __future__ import annotations

import time
import webbrowser
from collections.abc import Callable

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from chessvision.pro.entitlement import FREE, Entitlements, Feature
from chessvision.pro.licence import verify
from chessvision.ui.panels import heading
from chessvision.ui.theme import SPACE

PRICE = "from update 2.2, for a fixed price (planned: $4.99 a month or $39.99 a year)"


class ProView(QWidget):
    activated = pyqtSignal(str)  # the licence token, to save in config.json

    def __init__(self, ent: Callable[[], Entitlements], public_key: bytes, sales_open: bool, buy_url: str,
                 now: Callable[[], float] = time.time, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ent, self.public_key, self.now = ent, public_key, now
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, SPACE(1), 0)
        lay.setSpacing(SPACE(1.5))
        lay.addWidget(heading("Ihatechess Pro", "06"))
        self.state = QLabel(ent().label)
        self.state.setObjectName("h3")
        lay.addWidget(self.state)
        table = QTableWidget(len(Feature), 2)
        table.setHorizontalHeaderLabels(["Feature", "Free"])
        table.verticalHeader().setVisible(False)
        for r, f in enumerate(Feature):
            table.setItem(r, 0, QTableWidgetItem(f.value))
            table.setItem(r, 1, QTableWidgetItem("✓" if f in FREE else "Pro"))
        table.resizeColumnsToContents()
        lay.addWidget(table)
        note = QLabel(f"Pro: {PRICE}. Everything else stays free. Ihatechess is open source; Pro pays for the "
                      "AI coach server and keeps development going.")
        note.setObjectName("caption")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.buy = QPushButton("Get Pro" if sales_open and buy_url else "Pro arrives in update 2.2")
        self.buy.setEnabled(bool(sales_open and buy_url))
        self.buy.clicked.connect(lambda: webbrowser.open(buy_url))
        lay.addWidget(self.buy)
        self.key = QLineEdit()
        self.key.setPlaceholderText("Paste your licence key")
        lay.addWidget(self.key)
        self.activate = QPushButton("Activate licence")
        self.activate.clicked.connect(self._activate)
        lay.addWidget(self.activate)
        self.status = QLabel("")
        self.status.setObjectName("caption")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        lay.addStretch(1)

    def _activate(self) -> None:
        token = self.key.text().strip()
        lic = verify(token, self.public_key, self.now()) if self.public_key else None
        if lic is None:
            self.status.setText("That licence key is not valid (or has expired). Check it and try again.")
            return
        self.status.setText(f"Pro until {time.strftime('%Y-%m-%d', time.gmtime(lic.expires))}. Thank you!")
        self.activated.emit(token)
        self.state.setText(self.ent().label)
