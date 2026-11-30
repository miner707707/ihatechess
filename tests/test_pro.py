"""Pro licences: Ed25519-signed tokens, checked offline; features gated in the services once sales are open."""

from __future__ import annotations

import base64
import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from chessvision.pro.entitlement import Entitlements, Feature, ProRequired
from chessvision.pro.licence import issue, verify

NOW = 1_800_000_000
DAY = 86_400


def _keys() -> tuple[Ed25519PrivateKey, bytes]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def test_issued_licence_verifies() -> None:
    priv, pub = _keys()
    token = issue(priv, "lic_123", plan="pro", expires=NOW + 30 * DAY, issued=NOW)
    lic = verify(token, pub, NOW)
    assert lic is not None and (lic.id, lic.plan, lic.expires) == ("lic_123", "pro", NOW + 30 * DAY)


@pytest.mark.parametrize("case", ["expired", "wrong_key", "tampered", "garbage", "empty"])
def test_bad_licences_are_rejected(case: str) -> None:
    priv, pub = _keys()
    token = issue(priv, "lic_1", plan="pro", expires=NOW + DAY, issued=NOW)
    if case == "expired":
        assert verify(token, pub, NOW + 2 * DAY) is None
    elif case == "wrong_key":
        assert verify(token, _keys()[1], NOW) is None
    elif case == "tampered":  # someone edits the payload to extend the expiry
        body, sig = token.split(".")
        data = json.loads(base64.urlsafe_b64decode(body + "=="))
        data["exp"] += 365 * DAY
        forged = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
        assert verify(f"{forged}.{sig}", pub, NOW) is None
    elif case == "garbage":
        assert verify("not-a-licence", pub, NOW) is None
    else:
        assert verify("", pub, NOW) is None and verify(token, b"", NOW) is None


def test_free_users_keep_the_core_and_pro_unlocks_the_rest() -> None:
    priv, pub = _keys()
    free = Entitlements.from_token("", pub, NOW, sales_open=True)
    assert free.allows(Feature.ENGINE_ANALYSIS) and free.allows(Feature.PGN_IMPORT) and free.allows(Feature.GAME_COACH)
    for f in (Feature.CHESSCOM_SYNC, Feature.LONG_TERM_INSIGHTS, Feature.ALL_COACHES, Feature.AI_COACH):
        assert not free.allows(f)
        with pytest.raises(ProRequired):
            free.require(f)
    pro = Entitlements.from_token(issue(priv, "lic_9", "pro", NOW + DAY, NOW), pub, NOW, sales_open=True)
    assert pro.is_pro and all(pro.allows(f) for f in Feature)


def test_before_sales_open_everyone_gets_early_access() -> None:
    _, pub = _keys()
    early = Entitlements.from_token("", pub, NOW, sales_open=False)
    assert all(early.allows(f) for f in Feature) and early.label == "Early access: Pro features are free for now"


def test_sync_refuses_without_pro(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from chessvision.library.store import open_library
    from chessvision.sources.sync import sync_user

    class NeverCalled:
        name = "chesscom"

        def archives(self, username: str) -> list[str]:
            raise AssertionError("a Free user must not reach Chess.com through Ihatechess's sync")

    free = Entitlements.from_token("", _keys()[1], NOW, sales_open=True)
    with pytest.raises(ProRequired):
        sync_user(NeverCalled(), open_library(tmp_path / "l.db"), "ihc_alpha", ent=free)  # type: ignore[arg-type]


def test_licence_tool_keygen_then_issue(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """The developer tool, run on a copy of the project: the key it writes checks the licences it issues."""
    import re
    import shutil
    import subprocess
    import sys
    import time
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    proj = tmp_path / "proj"
    for d in ("src", "tools"):
        shutil.copytree(root / d, proj / d, ignore=shutil.ignore_patterns("__pycache__"))

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(proj / "tools" / "licence_tool.py"), *args],
                              capture_output=True, text=True)

    assert run("keygen", str(proj / "key.pem")).returncode != 0  # refuses a private key inside the project
    key = tmp_path / "private.pem"
    assert run("keygen", str(key)).returncode == 0
    assert run("keygen", str(key)).returncode != 0  # never overwrites an existing private key
    token = run("issue", str(key), "lic_42", "--days", "3").stdout.strip()
    hexkey = re.search(r'PUBLIC_KEY = bytes\.fromhex\("([0-9a-f]{64})"\)', (proj / "src/chessvision/pro/keys.py").read_text())
    lic = verify(token, bytes.fromhex(hexkey.group(1)), time.time())
    assert lic is not None and lic.id == "lic_42"


def test_backend_licence_verifies_in_the_app() -> None:
    """A licence issued by the backend (backend/src/licence.js) is accepted by the app's check."""
    import json as _json
    import shutil
    import subprocess
    import time
    from pathlib import Path

    if shutil.which("node") is None:
        pytest.skip("node not installed")
    backend = Path(__file__).resolve().parents[1] / "backend"
    script = """
import { issue, importKeys } from "./src/licence.js";
const kp = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]);
const env = { LICENCE_PRIVATE_KEY: Buffer.from(await crypto.subtle.exportKey("pkcs8", kp.privateKey)).toString("base64"),
              LICENCE_PUBLIC_KEY: Buffer.from(await crypto.subtle.exportKey("raw", kp.publicKey)).toString("hex") };
const keys = await importKeys(env);
const now = Math.floor(Date.now() / 1000);
console.log(JSON.stringify({ pub: env.LICENCE_PUBLIC_KEY, token: await issue(keys.privateKey, "sub_x", "pro", now + 3600, now) }));
"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=backend, capture_output=True, text=True,
                         check=True).stdout
    data = _json.loads(out)
    lic = verify(data["token"], bytes.fromhex(data["pub"]), time.time())
    assert lic is not None and (lic.id, lic.plan) == ("sub_x", "pro")
