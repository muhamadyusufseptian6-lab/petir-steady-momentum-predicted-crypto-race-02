"""Petir Steady Momentum: low-exposure trend for a two-split MPPM(gamma=10) race.

One named mechanism: a fast trend (EMA6 vs EMA24 plus 12h momentum) traded
long or short on BTC/ETH/SOL, sized by realised volatility and hard-capped
so a single split cannot ruin the score.  Invalidation is explicit: the
signal flipping through +0.2% (for a short) / -0.2% (for a long), a split
loss of 0.30% of equity, or the split clock reaching its flatten window.

Pure functions only; the live runner in bot.py owns all network I/O.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

COINS = ("BTC-USD", "ETH-USD", "SOL-USD")
KRAKEN_PAIRS = {"BTC-USD": "XBTUSD", "ETH-USD": "ETHUSD", "SOL-USD": "SOLUSD"}

GROSS_CAP = 0.15          # total |exposure| as a share of equity
PER_COIN_CAP = 0.06       # per-coin |exposure| cap
VOL_TARGET_DAILY = 0.008  # per-coin daily-vol budget before the cap
SIGNAL_GATE = 0.002       # |score| below this is noise: stay flat
SPLIT_LOSS_STOP = -0.0030   # flatten and stop for the split at -0.30%
SPLIT_PROFIT_LOCK = 0.0025  # above +0.25% in a split, cut gross to a third
MIN_TRADE_USD = 400.0
MAX_ORDER_USD = 3000.0


def ema(values: list[float], span: int) -> list[float]:
    if not values:
        return []
    k = 2.0 / (span + 1.0)
    out = [values[0]]
    for value in values[1:]:
        out.append(out[-1] + k * (value - out[-1]))
    return out


def trend_score(closes: list[float]) -> float:
    """Fast-trend score from hourly closes, oldest first.

    Positive means the fast trend points up.  Needs at least 72 hourly
    closes so the EMA24 and the 12h momentum leg are both warmed up.
    """
    if len(closes) < 72:
        raise ValueError("need at least 72 hourly closes")
    fast = ema(closes, 6)[-1]
    slow = ema(closes, 24)[-1]
    momentum_12h = closes[-1] / closes[-13] - 1.0
    return 2.0 * (fast / slow - 1.0) + 0.5 * momentum_12h


def daily_volatility(closes: list[float]) -> float:
    """Realised daily volatility from the last 72 hourly log returns."""
    if len(closes) < 73:
        raise ValueError("need at least 73 hourly closes")
    returns = [math.log(closes[i] / closes[i - 1]) for i in range(len(closes) - 72, len(closes))]
    return statistics.pstdev(returns) * math.sqrt(24.0)


@dataclass(frozen=True)
class Target:
    symbol: str
    score: float
    weight: float  # signed share of equity; negative is short


def target_weights(closes_by_symbol: dict[str, list[float]], gross_scale: float = 1.0) -> list[Target]:
    """Signed target weights, volatility-sized and gross-capped."""
    raw: list[Target] = []
    for symbol in COINS:
        closes = closes_by_symbol[symbol]
        score = trend_score(closes)
        if abs(score) < SIGNAL_GATE:
            raw.append(Target(symbol, score, 0.0))
            continue
        vol = max(daily_volatility(closes), 0.005)
        weight = min(PER_COIN_CAP, VOL_TARGET_DAILY / vol)
        raw.append(Target(symbol, score, math.copysign(weight, score)))
    gross = sum(abs(t.weight) for t in raw)
    cap = GROSS_CAP * gross_scale
    if gross > cap and gross > 0:
        raw = [Target(t.symbol, t.score, t.weight * cap / gross) for t in raw]
    elif gross_scale != 1.0:
        raw = [Target(t.symbol, t.score, t.weight * gross_scale) for t in raw]
    return raw


def split_gross_scale(split_return: float) -> float:
    """0.0 means flatten-and-stop; a third means protect a good split."""
    if split_return <= SPLIT_LOSS_STOP:
        return 0.0
    if split_return >= SPLIT_PROFIT_LOCK:
        return 1.0 / 3.0
    return 1.0


def mppm_gamma10(split_returns: list[float]) -> float:
    """Annualised MPPM at gamma=10 over daily split returns (rf = 0)."""
    if not split_returns:
        return 0.0
    gamma = 10.0
    mean = sum((1.0 + r) ** (1.0 - gamma) for r in split_returns) / len(split_returns)
    return 365.0 / (1.0 - gamma) * math.log(mean)


def order_slices(delta_usd: float) -> list[float]:
    """Split a rebalance delta into tranches no larger than MAX_ORDER_USD."""
    if abs(delta_usd) < MIN_TRADE_USD:
        return []
    count = math.ceil(abs(delta_usd) / MAX_ORDER_USD)
    return [delta_usd / count] * count
