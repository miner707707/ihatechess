"""The public key that checks Pro licences, and whether Pro is on sale yet.

``python tools/licence_tool.py keygen PATH`` creates the private key (keep it OUT of git) and writes the
matching public key here. While SALES_OPEN is False every copy gets the Pro features ("early access").
"""

PUBLIC_KEY = b""  # 32-byte raw Ed25519 public key; empty = no licences can be checked yet
SALES_OPEN = False  # True once real payments are set up (see docs/2.0/business-and-launch.md, section 6)
BUY_URL = ""  # checkout page, e.g. the payment provider's hosted checkout link
