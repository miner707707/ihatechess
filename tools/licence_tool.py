#!/usr/bin/env python3
"""Developer tool for Pro licences. The private key never goes into git.

    python tools/licence_tool.py keygen ~/ihatechess-licence-key.pem   # once: new key pair, writes pro/keys.py
    python tools/licence_tool.py issue ~/ihatechess-licence-key.pem lic_0001 --days 31   # prints a licence key
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, NoEncryption, PrivateFormat, PublicFormat, load_pem_private_key)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chessvision.pro.licence import issue  # noqa: E402

KEYS = ROOT / "src" / "chessvision" / "pro" / "keys.py"


def keygen(path: Path) -> None:
    if path.exists():
        sys.exit(f"{path} exists; refusing to overwrite a private key")
    if ROOT in path.resolve().parents:
        sys.exit("keep the private key outside the project folder, so it can never be committed")
    priv = Ed25519PrivateKey.generate()
    path.write_bytes(priv.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    path.chmod(0o600)
    pub = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    line = f'PUBLIC_KEY = bytes.fromhex("{pub.hex()}")  # 32-byte raw Ed25519 public key'
    text = re.sub(r"^PUBLIC_KEY = .*$", lambda _m: line, KEYS.read_text(), count=1, flags=re.M)
    KEYS.write_text(text)
    print(f"private key: {path} (back it up; never share or commit it)\npublic key written to {KEYS}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keygen")
    k.add_argument("path", type=Path)
    i = sub.add_parser("issue")
    i.add_argument("path", type=Path)
    i.add_argument("licence_id")
    i.add_argument("--days", type=int, default=31)
    a = ap.parse_args()
    if a.cmd == "keygen":
        keygen(a.path.expanduser())
    else:
        priv = load_pem_private_key(a.path.expanduser().read_bytes(), password=None)
        now = int(time.time())
        print(issue(priv, a.licence_id, "pro", now + a.days * 86400, now))  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
