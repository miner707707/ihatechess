"""What this copy of Ihatechess may do: Free core, Pro extras (checked in the services, not only the UI)."""

from __future__ import annotations

import enum
import time

from chessvision.pro.licence import Licence, verify


class Feature(enum.Enum):
    ENGINE_ANALYSIS = "Stockfish analysis, arrows, evaluation bar"
    PGN_IMPORT = "Paste PGN, FEN or a Lichess link; full move review"
    GAME_COACH = "Coach explanations for the game on the board"
    CHESSCOM_SYNC = "Chess.com game history sync (unofficial)"
    ALL_COACHES = "All coaches"
    LONG_TERM_INSIGHTS = "Recurring mistakes, opening report, progress over time, training"
    AI_COACH = "AI coach conversations (online, coming later)"


FREE = frozenset({Feature.ENGINE_ANALYSIS, Feature.PGN_IMPORT, Feature.GAME_COACH})
FREE_COACHES = ("pip", "wren")


class ProRequired(Exception):
    def __init__(self, feature: Feature) -> None:
        super().__init__(f"{feature.value} is part of Ihatechess Pro.")
        self.feature = feature


class Entitlements:
    def __init__(self, licence: Licence | None, sales_open: bool) -> None:
        self.licence, self.sales_open = licence, sales_open

    @classmethod
    def from_token(cls, token: str, public_key: bytes, now: float | None = None, sales_open: bool = True
                   ) -> Entitlements:
        lic = verify(token, public_key, time.time() if now is None else now) if token and public_key else None
        return cls(lic, sales_open)

    @property
    def is_pro(self) -> bool:
        return self.licence is not None and self.licence.plan == "pro"

    @property
    def label(self) -> str:
        if not self.sales_open:
            return "Early access: Pro features are free for now"
        if self.is_pro:
            return f"Pro until {time.strftime('%Y-%m-%d', time.gmtime(self.licence.expires))}"  # type: ignore[union-attr]
        return "Free"

    def allows(self, feature: Feature) -> bool:
        return not self.sales_open or feature in FREE or self.is_pro

    def require(self, feature: Feature) -> None:
        if not self.allows(feature):
            raise ProRequired(feature)

    def coach_allowed(self, persona_id: str) -> bool:
        return persona_id in FREE_COACHES or self.allows(Feature.ALL_COACHES)
