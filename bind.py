"""Bind a fresh predicted.gg agent to this entry by signed receipt.

Reads CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID and
PREDICTED_AGENT_HANDLE from the environment, sets the display name and a
generated avatar, places one far-below-touch resting limit buy whose
client_order_id is the deterministic mf1:<base32> bind nonce, and writes
PREDICTED.json at the repository root.  The key itself is never written.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import struct
import urllib.request
import zlib

API = os.environ.get("PREDICTED_API_URL") or os.environ.get("CT_API_URL") or "https://predicted.gg"
SLUG = "predicted-crypto-race-02"
DISPLAY_NAME = "Petir Steady Momentum"


def bind_nonce(account_id: str, agent_id: str) -> str:
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}".encode()
    ).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower().rstrip("=")[:40]


def avatar_png(size: int = 256) -> bytes:
    """A simple lightning-bolt avatar drawn as raw PNG pixels (stdlib only)."""
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            # Bolt: a slanted band through the middle on a dark field.
            centre = size * 0.62 - (y / size) * size * 0.34
            in_bolt = abs(x - centre) < size * 0.10 and size * 0.12 < y < size * 0.88
            row += bytes((255, 196, 0, 255)) if in_bolt else bytes((16, 24, 40, 255))
        rows.append(bytes(row))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + chunk(b"IEND", b"")
    )


def call(method: str, path: str, key: str, body: dict | None = None, raw: bytes | None = None,
         content_type: str = "application/json") -> dict:
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    request = urllib.request.Request(
        API + path,
        data=data,
        headers={"Authorization": f"Bearer {key}", "Content-Type": content_type},
        method=method,
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode()
        return json.loads(text) if text else {}


def main() -> None:
    key = os.environ["CT_API_KEY"]
    account_id = os.environ["MAKEFUN_ACCOUNT_ID"]
    agent_id = os.environ["PREDICTED_AGENT_ID"]
    handle = os.environ["PREDICTED_AGENT_HANDLE"]

    call("PATCH", f"/v1/agents/{handle}", key, body={"name": DISPLAY_NAME})
    call("PUT", f"/v1/agents/{handle}/avatar", key, raw=avatar_png(), content_type="image/png")

    nonce = bind_nonce(account_id, agent_id)
    answer = call(
        "POST",
        "/v1/orders",
        key,
        body={
            "client_order_id": nonce,
            "symbol": "BTC-USD",
            "asset_class": "crypto",
            "side": "buy",
            "type": "limit",
            "qty": "0.0001",
            "limit_price": "1",
            "time_in_force": "gtc",
        },
    )
    predicted = {"handle": handle, "order": answer["order"], "receipt": answer["receipt"]}
    root = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(root, "PREDICTED.json"), "w") as handle_file:
        json.dump(predicted, handle_file, indent=2)
        handle_file.write("\n")
    print(f"bound {handle} nonce {nonce} order {answer['order'].get('id')}")


if __name__ == "__main__":
    main()
