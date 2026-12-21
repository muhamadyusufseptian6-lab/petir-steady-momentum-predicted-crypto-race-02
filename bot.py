"""Live race runner for Petir Steady Momentum on predicted.gg (paper only).

Runs on the entrant's own machine, never in the grading sandbox.  Reads the
agent key from CT_API_KEY (never committed), prices from Kraken's public
OHLC endpoint (no key), and tags every race order mf1.<commit8>.<n> where
commit8 comes from RACE_COMMIT8, the submitted commit's first 8 hex chars.

Guards, in order: split flatten window, split loss stop, profit lock,
gross/per-coin caps from strategy.py, one rebalance pass per poll, and a
hard stop at the race end.  State (order counter, split-open equity) lives
in a local JSON file so a restart never reuses a client_order_id.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strategy import COINS, KRAKEN_PAIRS, order_slices, split_gross_scale, target_weights

API = os.environ.get("PREDICTED_API_URL") or os.environ.get("CT_API_URL") or "https://predicted.gg"
RACE_END = datetime(2026, 12, 22, 21, 15, tzinfo=timezone.utc)
POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "300"))


def http_json(method: str, url: str, body: dict | None = None, key: str | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def kraken_closes(symbol: str) -> list[float]:
    pair = KRAKEN_PAIRS[symbol]
    payload = http_json("GET", f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60")
    rows = next(iter(payload["result"].values()))
    return [float(row[4]) for row in rows]


class RaceBot:
    def __init__(self) -> None:
        self.key = os.environ["CT_API_KEY"]
        self.commit8 = os.environ["RACE_COMMIT8"].lower()
        if len(self.commit8) != 8:
            raise SystemExit("RACE_COMMIT8 must be the submitted commit's first 8 hex chars")
        self.state_path = os.environ.get("BOT_STATE", os.path.expanduser("~/.petir-steady-momentum-state.json"))
        self.state = self._load_state()

    def _load_state(self) -> dict:
        try:
            with open(self.state_path) as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {"counter": 0, "split_day": None, "split_open_equity": None, "stopped_day": None}

    def _save_state(self) -> None:
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as handle:
            json.dump(self.state, handle)
        os.replace(tmp, self.state_path)

    def account(self) -> dict:
        return http_json("GET", f"{API}/v1/account", key=self.key)

    def positions(self) -> dict[str, float]:
        payload = http_json("GET", f"{API}/v1/positions", key=self.key)
        items = payload.get("items", payload if isinstance(payload, list) else [])
        out: dict[str, float] = {}
        for item in items:
            if item.get("symbol") in COINS:
                out[item["symbol"]] = float(item.get("qty", 0))
        return out

    def place(self, symbol: str, delta_usd: float, price: float) -> None:
        """One market order for a signed USD delta at the reference price."""
        self.state["counter"] += 1
        client_order_id = f"mf1.{self.commit8}.{self.state['counter']}"
        self._save_state()  # counter is durable before the order is sent
        body = {
            "client_order_id": client_order_id,
            "symbol": symbol,
            "asset_class": "crypto",
            "side": "buy" if delta_usd > 0 else "sell",
            "type": "market",
            "time_in_force": "gtc",
            "qty": f"{abs(delta_usd) / price:.8f}",
        }
        try:
            answer = http_json("POST", f"{API}/v1/orders", body=body, key=self.key)
            order = answer.get("order", {})
            print(f"{client_order_id} {body['side']} {symbol} ${abs(delta_usd):.0f} -> {order.get('status')}", flush=True)
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")[:300]
            print(f"{client_order_id} {symbol} rejected HTTP {error.code}: {detail}", flush=True)

    def rebalance(self, targets_usd: dict[str, float], prices: dict[str, float]) -> None:
        held = self.positions()
        for symbol in COINS:
            current_usd = held.get(symbol, 0.0) * prices[symbol]
            for slice_usd in order_slices(targets_usd[symbol] - current_usd):
                self.place(symbol, slice_usd, prices[symbol])
                time.sleep(2)

    def flatten(self, prices: dict[str, float]) -> None:
        self.rebalance({symbol: 0.0 for symbol in COINS}, prices)

    def run_once(self, now: datetime) -> None:
        closes = {symbol: kraken_closes(symbol) for symbol in COINS}
        prices = {symbol: closes[symbol][-1] for symbol in COINS}
        equity = float(self.account()["equity"])

        day = now.date().isoformat()
        if self.state["split_day"] != day:
            self.state.update(split_day=day, split_open_equity=equity)
            self._save_state()
        split_return = equity / float(self.state["split_open_equity"]) - 1.0

        minutes_to_midnight = (24 * 60) - (now.hour * 60 + now.minute)
        if now >= RACE_END or minutes_to_midnight <= 10:
            print(f"flatten window: equity ${equity:.2f} split {split_return:+.4%}", flush=True)
            self.flatten(prices)
            return
        if self.state.get("stopped_day") == day:
            print(f"split stop already hit today; staying flat, equity ${equity:.2f}", flush=True)
            return

        scale = split_gross_scale(split_return)
        if scale == 0.0:
            print(f"split loss stop at {split_return:+.4%}; flattening for the split", flush=True)
            self.state["stopped_day"] = day
            self._save_state()
            self.flatten(prices)
            return

        targets = target_weights(closes, gross_scale=scale)
        print(
            f"equity ${equity:.2f} split {split_return:+.4%} scale {scale:.2f} "
            + " ".join(f"{t.symbol} score {t.score:+.4f} w {t.weight:+.3f}" for t in targets),
            flush=True,
        )
        self.rebalance({t.symbol: t.weight * equity for t in targets}, prices)

    def run_forever(self) -> None:
        while True:
            now = datetime.now(timezone.utc)
            if now >= RACE_END:
                closes = {symbol: kraken_closes(symbol) for symbol in COINS}
                self.flatten({symbol: closes[symbol][-1] for symbol in COINS})
                print("race end reached; flat and stopping", flush=True)
                return
            try:
                self.run_once(now)
            except Exception as error:  # keep racing through transient feed/API faults
                print(f"poll failed: {error!r}", flush=True)
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    bot = RaceBot()
    if "--once" in sys.argv:
        bot.run_once(datetime.now(timezone.utc))
    else:
        bot.run_forever()
