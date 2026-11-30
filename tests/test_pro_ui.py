"""Pro in the UI: Free users see what Pro adds and can activate a licence; the gates hold in each screen."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from chessvision.library.store import open_library
from chessvision.pro.entitlement import Entitlements
from chessvision.pro.licence import issue

pytestmark = pytest.mark.gui
NOW = 1_800_000_000
PRIV = Ed25519PrivateKey.generate()
PUB = PRIV.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
FREE = Entitlements.from_token("", PUB, NOW, sales_open=True)


class Untouchable:
    name = "chesscom"

    def archives(self, username: str) -> list[str]:
        raise AssertionError("no request for a Free user")


def test_free_user_sync_explains_pro(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.library_view import LibraryView

    v = LibraryView(open_library(tmp_path / "l.db"), Untouchable(), "ihc_alpha", ent=lambda: FREE)  # type: ignore[arg-type]
    qtbot.addWidget(v)
    v.sync()
    assert "Pro" in v.status.text()


def test_free_user_gets_free_coaches_and_no_long_term_report(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.coach_view import CoachView

    v = CoachView(open_library(tmp_path / "l.db"), lambda: "ihc_alpha", lambda *a: [], ent=lambda: FREE)
    qtbot.addWidget(v)
    assert [v.coach.itemText(i).split(":")[0][3:] for i in range(v.coach.count())] == ["Pip", "Professor Wren"]
    v.analyse_games()
    assert "Pro" in v.status.text()


def test_activating_a_valid_licence(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.pro_view import ProView

    v = ProView(lambda: FREE, PUB, sales_open=True, buy_url="", now=lambda: NOW)
    qtbot.addWidget(v)
    v.key.setText("forged.key")
    v.activate.click()
    assert "not valid" in v.status.text()
    token = issue(PRIV, "lic_1", "pro", NOW + 86_400, NOW)
    with qtbot.waitSignal(v.activated, timeout=1000) as sig:
        v.key.setText(token)
        v.activate.click()
    assert sig.args[0] == token and "Pro until" in v.status.text()


def test_buy_button_waits_for_sales(qtbot) -> None:  # type: ignore[no-untyped-def]
    from chessvision.ui.pro_view import ProView

    v = ProView(lambda: Entitlements(None, sales_open=False), PUB, sales_open=False, buy_url="", now=lambda: NOW)
    qtbot.addWidget(v)
    assert not v.buy.isEnabled() and "Early access" in v.state.text()
