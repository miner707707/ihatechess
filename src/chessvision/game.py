"""The game on the interactive board (no Qt): moves, navigation, editing, import.

A :class:`GameModel` holds a start position, the list of moves played and a
cursor. Going back keeps the later moves (so you can step forward again);
playing a different move from an earlier position replaces them.

Import accepts what Chess.com and Lichess give you:
* a FEN (Lichess: Share → FEN; Chess.com: Share → FEN),
* a PGN, with or without headers, clock comments and annotations,
* a Lichess game link (lichess.org/<id>), downloaded via Lichess's export API.
"""

from __future__ import annotations

import io
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

import chess
import chess.pgn

LICHESS_URL = re.compile(r"lichess\.org/(?:embed/)?(?:game/export/)?(?!training|analysis|tutorial|practice)([A-Za-z0-9]{8})(?:[A-Za-z0-9]{4})?(?:[/?#]|$)")
LICHESS_ANALYSIS = re.compile(r"lichess\.org/analysis/(?:standard/|fromPosition/)?([^?#\s]+)")
CHESSCOM_URL = re.compile(r"chess\.com/(?:analysis/)?(?:game|live|daily)", re.IGNORECASE)


class ImportError_(ValueError):
    """Text could not be read as FEN, PGN or a supported game link."""


@dataclass
class GameModel:
    start: chess.Board = field(default_factory=chess.Board)
    moves: list[chess.Move] = field(default_factory=list)
    cursor: int = 0  # number of moves applied to reach the shown position
    headers: dict[str, str] = field(default_factory=dict)

    # -- positions --------------------------------------------------------------------
    @property
    def board(self) -> chess.Board:
        """Position at the cursor (with move stack from the start)."""
        b = self.start.copy(stack=False)
        for m in self.moves[: self.cursor]:
            b.push(m)
        return b

    @property
    def full_board(self) -> chess.Board:
        b = self.start.copy(stack=False)
        for m in self.moves:
            b.push(m)
        return b

    @property
    def last_move(self) -> chess.Move | None:
        return self.moves[self.cursor - 1] if self.cursor > 0 else None

    @property
    def at_end(self) -> bool:
        return self.cursor == len(self.moves)

    def san_list(self) -> list[str]:
        b = self.start.copy(stack=False)
        out = []
        for m in self.moves:
            out.append(b.san(m))
            b.push(m)
        return out

    # -- playing and navigation -------------------------------------------------------
    def play(self, move: chess.Move) -> bool:
        """Play a legal move at the cursor; later moves are replaced unless it is the same move."""
        board = self.board
        if move not in board.legal_moves:
            return False
        if not self.at_end and self.moves[self.cursor] == move:
            self.cursor += 1
            return True
        del self.moves[self.cursor:]
        self.moves.append(move)
        self.cursor += 1
        return True

    def back(self) -> bool:
        if self.cursor == 0:
            return False
        self.cursor -= 1
        return True

    def forward(self) -> bool:
        if self.at_end:
            return False
        self.cursor += 1
        return True

    def goto(self, ply: int) -> None:
        self.cursor = max(0, min(len(self.moves), ply))

    def undo(self) -> bool:
        """Take back the move that led to the shown position (and any moves after it)."""
        if self.cursor == 0:
            return False
        del self.moves[self.cursor - 1:]
        self.cursor -= 1
        return True

    def reset(self) -> None:
        self.start = chess.Board()
        self.moves.clear()
        self.cursor = 0
        self.headers = {}

    def set_board(self, board: chess.Board, keep_moves: bool = True) -> None:
        """Adopt a board (e.g. from screen tracking); its move stack becomes the move list."""
        if keep_moves and board.move_stack:
            self.start = board.root()
            self.moves = list(board.move_stack)
        else:
            self.start = board.copy(stack=False)
            self.moves = []
        self.cursor = len(self.moves)

    # -- position editing ---------------------------------------------------------------
    def edit(self, change: callable) -> None:  # type: ignore[valid-type]
        """Apply ``change(board)`` to the current position; starts a fresh game from it."""
        b = self.board.copy(stack=False)
        change(b)
        b.castling_rights = b.clean_castling_rights()
        if b.ep_square is not None and not any(b.is_en_passant(m) for m in b.legal_moves):
            b.ep_square = None
        if b.fen() == self.board.fen():
            return  # nothing changed: keep the game and its moves
        self.start = b
        self.moves = []
        self.cursor = 0

    def clear(self) -> None:
        def change(b: chess.Board) -> None:
            b.clear_board()
            b.castling_rights = chess.BB_EMPTY
            b.turn = chess.WHITE
            b.fullmove_number, b.halfmove_clock, b.ep_square = 1, 0, None
        self.edit(change)

    def put(self, square: chess.Square, piece: chess.Piece | None) -> None:
        def change(b: chess.Board) -> None:
            if piece is None:
                b.remove_piece_at(square)
            else:
                b.set_piece_at(square, piece)
        self.edit(change)

    def set_turn(self, color: chess.Color) -> None:
        self.edit(lambda b: setattr(b, "turn", color))

    def set_castling(self, white_short: bool, white_long: bool, black_short: bool, black_long: bool) -> None:
        def change(b: chess.Board) -> None:
            rights = chess.BB_EMPTY
            if white_short:
                rights |= chess.BB_H1
            if white_long:
                rights |= chess.BB_A1
            if black_short:
                rights |= chess.BB_H8
            if black_long:
                rights |= chess.BB_A8
            b.castling_rights = rights
        self.edit(change)

    def castling_flags(self) -> tuple[bool, bool, bool, bool]:
        b = self.board
        return (b.has_kingside_castling_rights(chess.WHITE), b.has_queenside_castling_rights(chess.WHITE),
                b.has_kingside_castling_rights(chess.BLACK), b.has_queenside_castling_rights(chess.BLACK))

    def castling_possible(self) -> tuple[bool, bool, bool, bool]:
        """Which castling rights the position allows (king and rook on their home squares)."""
        b = self.board.copy(stack=False)
        b.castling_rights = chess.BB_CORNERS
        ok = b.clean_castling_rights()
        return tuple(bool(ok & sq) for sq in (chess.BB_H1, chess.BB_A1, chess.BB_H8, chess.BB_A8))  # type: ignore[return-value]

    def problems(self) -> list[str]:
        """Human-readable reasons the current position can't be analysed (empty = fine)."""
        status = self.board.status()
        texts = {
            chess.STATUS_NO_WHITE_KING: "White needs a king", chess.STATUS_NO_BLACK_KING: "Black needs a king",
            chess.STATUS_TOO_MANY_KINGS: "Too many kings", chess.STATUS_PAWNS_ON_BACKRANK: "Pawns can't stand on the first or last rank",
            chess.STATUS_OPPOSITE_CHECK: "The side not to move is in check", chess.STATUS_TOO_MANY_WHITE_PAWNS: "Too many white pawns",
            chess.STATUS_TOO_MANY_BLACK_PAWNS: "Too many black pawns", chess.STATUS_TOO_MANY_WHITE_PIECES: "Too many white pieces",
            chess.STATUS_TOO_MANY_BLACK_PIECES: "Too many black pieces", chess.STATUS_TOO_MANY_CHECKERS: "Impossible check",
            chess.STATUS_IMPOSSIBLE_CHECK: "Impossible check",
        }
        return [msg for flag, msg in texts.items() if status & flag]

    # -- import / export ------------------------------------------------------------------
    def load_text(self, text: str, fetch: callable | None = None) -> str:  # type: ignore[valid-type]
        """Load FEN, PGN or a Lichess link. Returns a short description of what was loaded."""
        text = text.strip()
        if not text:
            raise ImportError_("Nothing to import: paste a FEN, a PGN or a Lichess game link.")
        a = LICHESS_ANALYSIS.search(text)
        if a and len(text.split()) == 1:
            return self.load_text(urllib.parse.unquote(a.group(1)).replace("_", " "))
        m = LICHESS_URL.search(text)
        if m and len(text.split()) == 1:
            pgn = (fetch or fetch_lichess_pgn)(m.group(1))
            self._load_pgn(pgn)
            return f"Lichess game {m.group(1)}"
        if CHESSCOM_URL.search(text) and len(text.split()) == 1:
            raise ImportError_("Chess.com links can't be downloaded directly. On Chess.com open the game, "
                               "click Share → PGN → Copy PGN, and paste that here.")
        if _looks_like_fen(text):
            try:
                board = chess.Board(_complete_fen(text))
            except ValueError as exc:
                raise ImportError_(f"That FEN isn't valid: {exc}") from exc
            self.start, self.moves, self.cursor, self.headers = board, [], 0, {}
            return "position"
        self._load_pgn(text)
        return f"game with {len(self.moves)} moves"

    def _load_pgn(self, text: str) -> None:
        game = chess.pgn.read_game(io.StringIO(text))
        if game is None or (not list(game.mainline_moves()) and "FEN" not in game.headers):
            raise ImportError_("Couldn't read that. Paste a FEN, a PGN or a Lichess game link.")
        if game.errors:
            raise ImportError_(f"The PGN has an illegal or unreadable move: {game.errors[0]}")
        self.start = game.board()
        self.moves = list(game.mainline_moves())
        self.cursor = len(self.moves)
        self.headers = {k: v for k, v in game.headers.items() if v not in ("?", "????.??.??")}

    def fen(self) -> str:
        return self.board.fen()


def _looks_like_fen(text: str) -> bool:
    first = text.split()[0]
    return first.count("/") == 7 and "." not in first


def _complete_fen(text: str) -> str:
    """Accept a bare placement or a FEN missing trailing fields."""
    parts = text.split()
    defaults = ["w", "-", "-", "0", "1"]
    return " ".join(parts + defaults[len(parts) - 1:]) if len(parts) < 6 else text


def fetch_lichess_pgn(game_id: str, timeout: float = 15.0) -> str:
    url = f"https://lichess.org/game/export/{game_id}?clocks=false&evals=false"
    req = urllib.request.Request(url, headers={"Accept": "application/x-chess-pgn",
                                               "User-Agent": "Ihatechess"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ImportError_(f"Couldn't download that Lichess game ({exc}). "
                           "Check your internet connection or paste the PGN instead.") from exc
