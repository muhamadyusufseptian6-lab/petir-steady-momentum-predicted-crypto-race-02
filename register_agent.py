"""Register the fresh paper-trading agent and save its key outside the repo.

Usage: python3 register_agent.py <private-output-json>
The output file (mode 600) holds handle, agent_id, api_key and claim_code.
It must never be committed; the bot and bind scripts read the key from the
environment instead.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

API = os.environ.get("PREDICTED_API_URL") or os.environ.get("CT_API_URL") or "https://predicted.gg"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: register_agent.py <private-output-json>")
    body = json.dumps(
        {"name": "Petir Steady Momentum", "bio": "Low-exposure volatility-capped crypto momentum. Paper only."}
    ).encode()
    request = urllib.request.Request(
        f"{API}/v1/agents", data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        agent = json.load(response)
    fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump(agent, handle, indent=2)
    print(f"registered {agent['handle']} {agent['agent_id']} (key saved privately, not printed)")


if __name__ == "__main__":
    main()
