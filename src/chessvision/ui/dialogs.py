"""Engine settings, fair-play notice and the sample labelling tool."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import cv2
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSpinBox,
    QVBoxLayout, QWidget)

from chessvision.appinfo import APP_NAME, FAIR_PLAY_NOTICE, LICENSE_NOTICE
from chessvision.chesslogic.placement import ALL_LABELS
from chessvision.config import EngineConfig
from chessvision.engine.discovery import EngineInfo, EngineValidationError, find_stockfish, validate_engine
from chessvision.ui.widgets import bgr_to_qimage
from chessvision.vision.samples import SampleStore


class EngineDialog(QDialog):
    def __init__(self, cfg: EngineConfig, info: EngineInfo | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Engine settings")
        self.cfg = dataclasses.replace(cfg)
        self.info = info
        form = QFormLayout()

        self.path = QLineEdit(cfg.path)
        self.path.setPlaceholderText("auto-detect (PATH, common install folders)")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        test = QPushButton("Test")
        test.clicked.connect(self._test)
        row = QHBoxLayout()
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        row.addWidget(test)
        form.addRow("Stockfish binary", row)
        self.engine_label = QLabel(info.name if info else "not checked")
        form.addRow("", self.engine_label)

        form.addRow("Strength", QLabel("Always full strength (Skill Level 20)"))

        self.depth = QSpinBox()
        self.depth.setRange(0, 60)
        self.depth.setSpecialValueText("no limit")
        self.depth.setValue(cfg.depth or 0)
        form.addRow("Depth limit", self.depth)
        self.time = QDoubleSpinBox()
        self.time.setRange(0.0, 120.0)
        self.time.setSingleStep(0.5)
        self.time.setSpecialValueText("no limit")
        self.time.setValue(cfg.time_limit_s or 0.0)
        form.addRow("Time limit (s)", self.time)
        self.multipv = QSpinBox()
        self.multipv.setRange(1, 5)
        self.multipv.setValue(cfg.multipv)
        form.addRow("Lines (multi-PV)", self.multipv)
        self.threads = QSpinBox()
        self.threads.setRange(1, 64)
        self.threads.setValue(cfg.threads)
        form.addRow("Threads", self.threads)
        self.hash = QSpinBox()
        self.hash.setRange(16, 16384)
        self.hash.setValue(cfg.hash_mb)
        form.addRow("Hash (MB)", self.hash)
        self.review_depth = QSpinBox()
        self.review_depth.setRange(4, 40)
        self.review_depth.setValue(cfg.review_depth)
        form.addRow("Review depth", self.review_depth)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(buttons)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Stockfish binary")
        if path:
            self.path.setText(path)
            self._test()

    def _test(self) -> None:
        found = find_stockfish(self.path.text().strip())
        if found is None:
            self.engine_label.setText("❌ not found")
            return
        try:
            self.info = validate_engine(found)
            self.engine_label.setText(f"✅ {self.info.name} ({found})")
        except EngineValidationError as exc:
            self.engine_label.setText(f"❌ {exc}")

    def result_config(self) -> EngineConfig:
        c = self.cfg
        c.path = self.path.text().strip()
        c.depth = self.depth.value() or None
        c.time_limit_s = self.time.value() or None
        c.multipv = self.multipv.value()
        c.threads = self.threads.value()
        c.hash_mb = self.hash.value()
        c.review_depth = self.review_depth.value()
        return c


def show_fair_play(parent: QWidget | None) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(f"{APP_NAME}: fair play")
    box.setIcon(QMessageBox.Icon.Warning)
    box.setText(FAIR_PLAY_NOTICE)
    box.setInformativeText(LICENSE_NOTICE)
    box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
    box.button(QMessageBox.StandardButton.Ok).setText("I understand")
    return box.exec() == QMessageBox.StandardButton.Ok


class LabelTool(QWidget):
    """Browse saved square crops and fix their labels (click a crop to relabel)."""

    def __init__(self, store: SampleStore) -> None:
        super().__init__()
        self.store = store
        self.setWindowTitle(f"{APP_NAME}: label training samples")
        self.filter = QComboBox()
        self.filter.addItems(["all", *ALL_LABELS])
        self.filter.currentTextChanged.connect(self.reload)
        self.counts = QLabel()
        top = QHBoxLayout()
        top.addWidget(QLabel(f"Samples in {store.root}"))
        top.addStretch(1)
        top.addWidget(QLabel("Show"))
        top.addWidget(self.filter)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid_host)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.counts)
        lay.addWidget(scroll, 1)
        self.resize(820, 640)
        self.reload()

    def reload(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        wanted = self.filter.currentText()
        items = [(lbl, p) for lbl, p in self.store.iter_samples() if wanted in ("all", lbl)]
        for i, (label, path) in enumerate(items[:600]):
            img = cv2.imread(str(path))
            if img is None:
                continue
            cell = QWidget()
            v = QVBoxLayout(cell)
            pic = QLabel()
            pic.setPixmap(QPixmap.fromImage(bgr_to_qimage(img)).scaled(
                64, 64, Qt.AspectRatioMode.KeepAspectRatio))
            combo = QComboBox()
            combo.addItems(list(ALL_LABELS))
            combo.setCurrentText(label)
            combo.currentTextChanged.connect(lambda new, p=path: self._relabel(p, new))
            v.addWidget(pic)
            v.addWidget(combo)
            self.grid.addWidget(cell, i // 8, i % 8)
        counts = self.store.counts()
        self.counts.setText("  ".join(f"{k}: {v}" for k, v in counts.items()))

    def _relabel(self, path: Path, label: str) -> None:
        self.store.relabel(path, label)
        self.reload()
