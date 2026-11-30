"""Control panel window and application wiring.

Threads: the sync loop and the engine service run on their own threads and
call back through :class:`Bridge` signals, which Qt delivers on the GUI
thread (queued connections). Nothing outside the GUI thread touches widgets.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import chess
import numpy as np
from PyQt6.QtCore import QObject, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QGuiApplication
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox)

from chessvision.analysis.review import GameReview, GameReviewer, engine_analyser
from chessvision.appinfo import APP_NAME
from chessvision.capture.coords import logical_to_physical, match_screens
from chessvision.capture.screen import ScreenGrabber
from chessvision.capture.sync_loop import FrameReport, LoopCallbacks, LoopSettings, SyncLoop
from chessvision.chesslogic.pgn_export import save_pgn
from chessvision.chesslogic.placement import labels_to_placement
from chessvision.chesslogic.tracker import GameTracker, TrackEvent, TrackerSettings
from chessvision.config import AppConfig, Region, data_dir_for, save_config
from chessvision.engine.discovery import EngineInfo, EngineValidationError, find_stockfish, validate_engine
from chessvision.engine.service import EngineService, EngineStatus
from chessvision.engine.strength import FULL_STRENGTH
from chessvision.ui.dialogs import EngineDialog, LabelTool, show_fair_play
from chessvision.ui.main_parts import AnalyseBoardMixin
from chessvision.ui.overlay import OverlayWindow
from chessvision.ui.widgets import CornerDialog, RegionSelection
from chessvision.vision.classifier import TemplateClassifier, piece_set_from_position
from chessvision.vision.grid import detect_grid, quad_from_rect, slice_squares, warp_board
from chessvision.vision.recognizer import RecognitionResult, Recognizer, load_classifier
from chessvision.vision.samples import SampleStore

log = logging.getLogger(__name__)


class Bridge(QObject):
    frame = pyqtSignal(object)
    event = pyqtSignal(object, object)
    engine_update = pyqtSignal(object)
    engine_status = pyqtSignal(object, str)
    review_progress = pyqtSignal(int, int)
    review_done = pyqtSignal(object)
    review_failed = pyqtSignal(str)


def _indicator(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def _set_state(lbl: QLabel, ok: bool | None, text: str) -> None:
    dot = {True: "🟢", False: "🔴", None: "⚪"}[ok]
    lbl.setText(f"{dot} {text}")


class MainWindow(AnalyseBoardMixin, QMainWindow):
    def __init__(self, cfg: AppConfig, cfg_path: Path) -> None:
        super().__init__()
        self.cfg = cfg
        self.cfg_path = cfg_path
        self.data_dir = data_dir_for(cfg)
        self.samples = SampleStore(self.data_dir / "samples")
        self.bridge = Bridge()
        self.grabber = ScreenGrabber()
        self.recognizer = Recognizer(load_classifier(cfg.recognition.method, self.data_dir,
                                                     cfg.recognition.piece_set))
        self.tracker = GameTracker(TrackerSettings())
        self.loop: SyncLoop | None = None
        self.engine: EngineService | None = None
        self.engine_info: EngineInfo | None = None
        self.overlay = OverlayWindow(cfg.overlay)
        self.last_result: RecognitionResult | None = None
        self.last_image: np.ndarray | None = None
        self.review: GameReview | None = None
        self._review_cancel: threading.Event | None = None
        self._region_selection: RegionSelection | None = None
        self._label_tool: LabelTool | None = None
        self._review_loader = None

        self.setWindowTitle(APP_NAME)
        self._build_ui()
        self._connect_bridge()
        if cfg.capture.region.is_set:
            self.overlay.set_region(cfg.capture.region)
        self.overlay.set_orientation(cfg.board.white_at_bottom)
        self._start_engine()
        self._refresh_indicators()

    # ---------------------------------------------------------------- UI construction
    def _connect_bridge(self) -> None:
        b = self.bridge
        b.frame.connect(self._on_frame)
        b.event.connect(self._on_event)
        b.engine_update.connect(self._on_engine_update)
        b.engine_status.connect(self._on_engine_status)
        b.review_progress.connect(lambda d, t: (self.review_progress.setMaximum(t),
                                                self.review_progress.setValue(d)))
        b.review_done.connect(self._on_review_done)
        b.review_failed.connect(self._on_review_failed)

    # ---------------------------------------------------------------- helpers
    def save(self) -> None:
        try:
            save_config(self.cfg, self.cfg_path)
        except OSError as exc:
            log.error("could not save config: %s", exc)

    def info(self, text: str) -> None:
        self.message.setText(text)
        self.statusBar().showMessage(text, 8000)

    def _phys_rect(self):  # type: ignore[no-untyped-def]
        screens = [Region(s.geometry().x(), s.geometry().y(), s.geometry().width(),
                          s.geometry().height()) for s in QGuiApplication.screens()]
        maps = match_screens(screens, [m.rect for m in self.grabber.monitors()])
        return logical_to_physical(self.cfg.capture.region, maps)

    def grab_region(self) -> np.ndarray | None:
        if not self.cfg.capture.region.is_set:
            return None
        return self.grabber.grab(self._phys_rect())

    def _manual_quad(self) -> np.ndarray | None:
        c = self.cfg.board.corners
        return np.asarray(c, dtype=np.float32) if c else None

    def _refresh_indicators(self) -> None:
        running = self.loop is not None and self.loop.running
        _set_state(self.ind_capture, running if running else None,
                   "Capture running" if running else "Capture stopped")
        status = self.engine.status if self.engine else EngineStatus.MISSING
        ok = {EngineStatus.READY: True, EngineStatus.ANALYSING: True,
              EngineStatus.MISSING: False, EngineStatus.CRASHED: False}.get(status)
        name = self.engine_info.name if self.engine_info else "Stockfish"
        _set_state(self.ind_engine, ok, f"Engine: {name} {status.value}")
        if not self.recognizer.ready:
            _set_state(self.ind_board, False, "No piece set: capture one from the start position")

    # ---------------------------------------------------------------- engine
    def _start_engine(self) -> None:
        path = find_stockfish(self.cfg.engine.path)
        if path is None:
            self.engine_info = None
            _set_state(self.ind_engine, False, "Stockfish not found: set its path in Engine settings")
            return
        try:
            self.engine_info = validate_engine(path)
        except EngineValidationError as exc:
            _set_state(self.ind_engine, False, f"Engine check failed: {exc}")
            return
        if self.engine is None:
            self.engine = EngineService(str(path), self.bridge.engine_update.emit,
                                        self.bridge.engine_status.emit,
                                        max_restarts=self.cfg.engine.max_restarts)
            self.engine.start()
        else:
            self.engine.set_path(str(path))
        self._apply_engine_options()

    def _apply_engine_options(self) -> None:
        if self.engine is None:
            return
        e = self.cfg.engine
        # Always full strength; options the engine doesn't know are skipped by EngineService.
        self.engine.set_options({"Threads": e.threads, "Hash": e.hash_mb, **FULL_STRENGTH})
        self.analyse_current()

    def _on_engine_status(self, status: EngineStatus, message: str) -> None:
        if status in (EngineStatus.CRASHED, EngineStatus.MISSING) and self._bot_request is not None:
            self._bot_request = None  # the engine gave up: stop waiting for the bot's move
            self.refresh()
        self._refresh_indicators()
        if message:
            self.info(f"Engine: {message}")

    def engine_settings(self) -> None:
        dlg = EngineDialog(self.cfg.engine, self.engine_info, self)
        if dlg.exec():
            self.cfg.engine = dlg.result_config()
            self.save()
            self._start_engine()

    # ---------------------------------------------------------------- capture loop
    def toggle_sync(self) -> None:
        if self.loop is not None and self.loop.running:
            self.loop.stop()
            self.loop = None
            self.overlay.hide()
            self.btn_sync.setText("▶ Start screen sync")
            self._refresh_indicators()
            self.refresh()
            return
        if not self.cfg.capture.region.is_set:
            self.info("Calibrate the board region first.")
            self.calibrate_region()
            return
        if not self.recognizer.ready:
            self.info("Capture a piece set first (set up the starting position on the board).")
            return
        if not self.cfg.fair_play_acknowledged:
            if not show_fair_play(self):
                return
            self.cfg.fair_play_acknowledged = True
            self.save()
        c = self.cfg.capture
        try:
            rect = self._phys_rect()
        except ValueError as exc:
            self.info(f"No screen for the region: {exc}")
            return
        self.loop = SyncLoop(
            grab=lambda: self.grabber.grab(rect),
            recognizer=self.recognizer,
            tracker=self.tracker,
            white_bottom=lambda: self.cfg.board.white_at_bottom,
            manual_quad=self._manual_quad,
            overlay=self.overlay.capture_overlay,
            settings=LoopSettings(interval_s=c.interval_s, hash_size=max(16, c.hash_size),
                                  change_threshold=c.change_threshold, stable_frames=c.stable_frames,
                                  overlay_settle_s=c.overlay_settle_s,
                                  board_lost_frames=c.board_lost_frames,
                                  min_square_confidence=self.cfg.recognition.min_square_confidence),
            callbacks=LoopCallbacks(on_frame=self.bridge.frame.emit, on_event=self.bridge.event.emit),
        )
        self.loop.start()
        self.overlay.set_region(self.cfg.capture.region)
        self.overlay.show()
        self.btn_sync.setText("■ Stop screen sync")
        self._refresh_indicators()
        self.board_view.interactive = False
        self.info("Screen sync running: the board follows the game on your screen.")

    def _on_frame(self, r: FrameReport) -> None:
        _set_state(self.ind_capture, True, f"Capture running ({r.captures_per_s:.1f}/s)"
                   + (f", {r.skipped}" if r.skipped and r.skipped != "unchanged" else ""))
        if r.skipped.startswith("blank"):
            self.info("Captures are blank. On macOS allow Screen Recording for this app "
                      "(System Settings → Privacy & Security), then restart it.")
        if not r.processed:
            return
        res = r.recognition
        if res is None:
            return
        if r.image is not None:
            self.last_image = r.image
            h, w = r.image.shape[:2]
            self.overlay.set_capture_size(h, w)
        if not res.ok:
            _set_state(self.ind_board, False, "Board not found" + (
                ": recalibrate or adjust corners" if r.board_lost else ""))
            self.overlay.set_board_rect(None)
            return
        self.last_result = res
        _set_state(self.ind_board, True, "Board recognised" + ("" if r.stable else " (settling)"))
        _set_state(self.ind_conf, not r.low_confidence,
                   f"FEN confidence: min {res.min_confidence:.2f}, mean {res.mean_confidence:.2f}")
        self.preview.set_position({s: v.label for s, v in res.squares.items()},
                                  {s: v.confidence for s, v in res.squares.items()},
                                  self.cfg.board.white_at_bottom)
        if res.quad is not None and r.image is not None:
            h, w = r.image.shape[:2]
            reg = self.cfg.capture.region
            x0, y0 = res.quad[0]
            x1, y1 = res.quad[2]
            sx, sy = reg.width / w, reg.height / h
            self.overlay.set_board_rect((x0 * sx, y0 * sy, (x1 - x0) * sx, (y1 - y0) * sy))

    def _on_event(self, ev: TrackEvent, _res: RecognitionResult) -> None:
        if ev.kind == "rejected":
            self.info(f"Position not accepted: {ev.reason}")
            return
        if ev.kind in ("new_game", "resync"):
            self.review = None
        if ev.kind == "resync":
            self.info("Lost track of the game; continuing from the position on screen.")
        board = self.tracker.board
        if board is not None:
            self.game.set_board(board.copy())
        last = ev.moves[-1] if ev.kind == "move" and len(ev.moves) == 1 else None
        self.refresh(animate=last)
        self.turn.setEnabled(not (board is not None and board.move_stack))

    # ---------------------------------------------------------------- toggles
    def _update_arrow_button(self) -> None:
        self.btn_arrows.setText("Hide arrows" if self.cfg.overlay.show_arrows else "Show arrows")

    def toggle_arrows(self) -> None:
        self.cfg.overlay.show_arrows = not self.cfg.overlay.show_arrows
        self.overlay.set_config(self.cfg.overlay)
        self.board_view.show_arrows = self.cfg.overlay.show_arrows
        self.board_view.update()
        self.chk_arrows.blockSignals(True)
        self.chk_arrows.setChecked(self.cfg.overlay.show_arrows)
        self.chk_arrows.blockSignals(False)
        self._update_arrow_button()
        self.save()

    def flip_board(self) -> None:
        self.cfg.board.flipped = not self.cfg.board.flipped
        self._orientation_changed()

    def set_player_color(self, idx: int) -> None:
        self.cfg.board.player_color = "white" if idx == 0 else "black"
        self.cfg.board.flipped = False
        self._orientation_changed()

    def _orientation_changed(self) -> None:
        self.overlay.set_orientation(self.cfg.board.white_at_bottom)
        self.board_view.set_white_bottom(self.cfg.board.white_at_bottom)
        if self.loop is not None:
            self.loop.invalidate()
        self.save()
        self.info("White at the bottom" if self.cfg.board.white_at_bottom else "Black at the bottom")
        if self.chk_bot.isChecked():
            self.refresh()  # the bot plays whichever side is at the top

    def set_turn(self, idx: int) -> None:
        color = chess.WHITE if idx == 0 else chess.BLACK
        self.tracker.settings.start_turn = color
        ok = self.loop.set_turn(color) if self.loop else self.tracker.set_turn(color)
        if ok:
            board = self.tracker.board
            if board is not None:
                self.game.set_board(board.copy())
            self.refresh()

    def new_game(self) -> None:
        if self.loop is not None:
            with self.loop.lock:
                self.tracker.reset(None)
            self.loop.invalidate()
        else:
            self.tracker.reset(None)
        self.review = None
        self.game.reset()
        self.refresh()
        self.overlay.set_analysis([], None)
        self.info("Waiting for a position…")

    # ---------------------------------------------------------------- calibration
    def calibrate_region(self) -> None:
        self.overlay.hide()
        self.hide()

        def done(region: Region) -> None:
            self._region_selection = None
            self.cfg.capture.region = region
            self.cfg.board.corners = None
            self.save()
            self.overlay.set_region(region)
            self.recognizer.forget_grid()
            if self.loop is not None:
                self.loop.invalidate()
            self.show()
            img = self.grab_region()
            if img is not None and detect_grid(img) is None:
                self.info("Board grid not detected automatically; adjust the corners by hand.")
                self.adjust_corners(img)
            else:
                self.info(f"Region saved: {region.width}x{region.height} at ({region.left}, {region.top}).")
            if not self.recognizer.ready:
                self.info("Now set up the starting position and click 'Capture piece set'.")
            if self.loop is not None:
                self.overlay.show()

        def cancel() -> None:
            self._region_selection = None
            self.show()
            if self.loop is not None:
                self.overlay.show()

        self._region_selection = RegionSelection(done, cancel)

    def adjust_corners(self, img: np.ndarray | None = None) -> None:
        if img is None or not isinstance(img, np.ndarray):
            img = self._grab_clean()
        if img is None:
            self.info("Calibrate the board region first.")
            return
        quad = self._manual_quad()
        if quad is None:
            grid = detect_grid(img)
            h, w = img.shape[:2]
            quad = grid.quad if grid else quad_from_rect(0, 0, w, h)
        dlg = CornerDialog(img, quad, self)
        if dlg.exec():
            self.cfg.board.corners = dlg.canvas.quad()
            self.save()
            self.recognizer.forget_grid()
            if self.loop is not None:
                self.loop.invalidate()
            self.info("Manual corners saved (Calibrate again to return to auto-detection).")

    def _grab_clean(self) -> np.ndarray | None:
        """Grab without our own windows (overlay, or this panel if it overlaps) on screen."""
        import time

        reg = self.cfg.capture.region
        overlaps = self.frameGeometry().intersects(QRect(reg.left, reg.top, reg.width, reg.height))
        hidden = [w for w in (self.overlay, self if overlaps else None) if w is not None and w.isVisible()]
        for w in hidden:
            w.hide()
        if hidden:
            end = time.monotonic() + 0.25  # let the compositor repaint what was underneath
            while time.monotonic() < end:
                QApplication.processEvents()
                time.sleep(0.02)
        try:
            return self.grab_region()
        finally:
            for w in hidden:
                w.show()

    def capture_piece_set(self) -> None:
        if not self.cfg.capture.region.is_set:
            self.info("Calibrate the board region first.")
            return
        side = "White" if self.cfg.board.white_at_bottom else "Black"
        if QMessageBox.question(self, "Capture piece set",
                                f"Set up the starting position on the board, with {side} at the "
                                "bottom, then press Yes.") != QMessageBox.StandardButton.Yes:
            return
        img = self._grab_clean()
        if img is None:
            return
        quad = self._manual_quad()
        if quad is None:
            grid = detect_grid(img)
            if grid is None:
                self.info("Board not found; adjust corners first.")
                self.adjust_corners(img)
                quad = self._manual_quad()
                if quad is None:
                    return
            else:
                quad = grid.quad
        crops = slice_squares(warp_board(img, quad), self.cfg.board.white_at_bottom)
        try:
            ps = piece_set_from_position(self.cfg.recognition.piece_set, crops)
        except ValueError as exc:
            self.info(f"Could not build a piece set: {exc}")
            return
        ps.save(self.data_dir / "piece_sets" / f"{ps.name}.npz")
        board = chess.BaseBoard()
        from chessvision.chesslogic.placement import piece_to_label

        for sq, crop in crops.items():
            self.samples.save(piece_to_label(board.piece_at(sq)), crop, tag="startpos")
        self.cfg.recognition.method = "template"
        self.recognizer.classifier = TemplateClassifier(ps)
        self.recognizer.forget_grid()
        self.save()
        self._refresh_indicators()
        self.info(f"Piece set '{ps.name}' saved. You can start screen sync now.")

    def correct_square(self, square: int, label: str) -> None:
        res = self.last_result
        if res is None:
            return
        crop = res.crops.get(square)
        if crop is not None:
            self.samples.save(label, crop, tag="correction")
        labels = {s: v.label for s, v in res.squares.items()}
        labels[square] = label
        placement = labels_to_placement(labels)
        ev = self.loop.apply_correction(placement) if self.loop else self.tracker.update(placement)
        self.preview.set_position(labels, {**{s: v.confidence for s, v in res.squares.items()},
                                           square: 1.0}, self.cfg.board.white_at_bottom)
        self.info(f"Correction saved as a training sample; tracker: {ev.kind} {ev.reason}")
        self._on_event(ev, res)

    def open_label_tool(self) -> None:
        self._label_tool = LabelTool(self.samples)
        self._label_tool.show()

    # ---------------------------------------------------------------- PGN / review
    def export_pgn(self) -> None:
        board = self._review_target()
        if not board.move_stack:
            self.info("No moves to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export PGN", "game.pgn", "PGN files (*.pgn)")
        if not path:
            return
        annotations = None
        if self.review and len(self.review.rows) == len(board.move_stack):
            annotations = self.review.annotations()
        save_pgn(Path(path), board, headers=self.game.headers, annotations=annotations)
        self.info(f"Saved {path}")

    def start_review(self) -> None:
        board = self._review_target()
        if not board.move_stack:
            self.info("No moves to analyse yet.")
            return
        path = find_stockfish(self.cfg.engine.path)
        if path is None:
            self.info("Stockfish not found.")
            return
        cancel = threading.Event()
        self._review_cancel = cancel
        game = board.copy()
        self._review_game = game
        e = self.cfg.engine
        acfg = self.cfg.analysis
        bridge = self.bridge

        def work() -> None:
            try:
                with engine_analyser(str(path), e.review_depth, e.review_time_limit_s,
                                     e.threads, e.hash_mb) as analyse:
                    review = GameReviewer(analyse, acfg).review(
                        game, progress=bridge.review_progress.emit, cancel=cancel)
                bridge.review_done.emit(review)
            except Exception as exc:  # noqa: BLE001
                log.exception("review failed")
                bridge.review_failed.emit(str(exc))

        threading.Thread(target=work, name="review", daemon=True).start()
        self._show_review_loader()
        self.btn_review.setEnabled(False)
        self.btn_review_cancel.setEnabled(True)
        self.review_summary.setText(f"Analysing {len(game.move_stack)} plies at depth {e.review_depth}…")

    def cancel_review(self) -> None:
        if self._review_cancel:
            self._review_cancel.set()
        self._close_review_loader()

    def _show_review_loader(self) -> None:
        from chessvision.gallery import gallery_dir_for, load_banner, load_pictures
        from chessvision.ui.loading import LoadingDialog

        folder = gallery_dir_for(self.cfg.ui.gallery_dir)
        pics = load_pictures(folder)
        dlg = LoadingDialog(pics, load_banner(folder, pics), self)
        dlg.panel.set_status("Getting the engine ready…", None)
        dlg.panel.cancel_requested.connect(self.cancel_review)
        self.bridge.review_progress.connect(dlg.set_progress)
        dlg.show()
        self._review_loader = dlg

    def _close_review_loader(self) -> None:
        dlg = getattr(self, "_review_loader", None)
        if dlg is not None:
            try:
                self.bridge.review_progress.disconnect(dlg.set_progress)
            except TypeError:
                pass
            dlg.close()
            self._review_loader = None

    def _on_review_done(self, review: GameReview) -> None:
        self._close_review_loader()
        self.review = review
        if getattr(self, "_review_game", None) is not None and not review.cancelled:
            self.coach_view.set_game(self._review_game, review)
        self.review_table.show_review(review)
        self.review_summary.setText(f"Opening: {review.opening}" if review.opening else "")
        self.btn_review.setEnabled(True)
        self.btn_review_cancel.setEnabled(False)
        self._after_review()

    def _on_review_failed(self, msg: str) -> None:
        self._close_review_loader()
        self.review_summary.setText(f"Review failed: {msg}")
        self.btn_review.setEnabled(True)
        self.btn_review_cancel.setEnabled(False)

    def offer_stockfish_help(self) -> None:
        """Plain-language help when no engine was found (first run)."""
        if self.engine_info is not None:
            return
        from chessvision.engine.discovery import app_folder

        box = QMessageBox(self)
        box.setWindowTitle("One more step: the chess engine")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText("ChessVision uses the free Stockfish chess engine, which isn't installed yet.")
        box.setInformativeText(
            "1. Click <b>Open download page</b> and download Stockfish for your computer.<br>"
            "2. Unzip it into the ChessVision folder (or leave it in Downloads).<br>"
            "3. Restart ChessVision; it finds Stockfish by itself.<br><br>"
            f"ChessVision folder: {app_folder()}<br>"
            "Already have it somewhere else? Click <b>Choose file…</b>.")
        download = box.addButton("Open download page", QMessageBox.ButtonRole.ActionRole)
        choose = box.addButton("Choose file…", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is download:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl("https://stockfishchess.org/download/"))
        elif box.clickedButton() is choose:
            path, _ = QFileDialog.getOpenFileName(self, "Select the Stockfish program")
            if path:
                self.cfg.engine.path = path
                self.save()
                self._start_engine()
                if self.engine_info is None:
                    QMessageBox.warning(self, "Not a chess engine",
                                        "That file did not respond like Stockfish. Pick the "
                                        "program file inside the Stockfish folder (on Windows "
                                        "it ends in .exe).")

    # ---------------------------------------------------------------- shutdown
    def closeEvent(self, e: QCloseEvent) -> None:  # noqa: N802
        if self.loop:
            self.loop.stop()
        if self._review_cancel:
            self._review_cancel.set()
        if self.engine:
            self.engine.stop()
        self.overlay.close()
        self.save()
        super().closeEvent(e)


def run_app(debug: bool = False, cfg_path: Path | None = None, splash: bool = True) -> int:
    """Kept for compatibility; the start-up sequence lives in ui/launcher.py."""
    from chessvision.ui.launcher import run

    return run(debug=debug, cfg_path=cfg_path, splash=splash)
