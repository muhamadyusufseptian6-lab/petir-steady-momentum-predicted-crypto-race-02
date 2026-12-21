# Petir Steady Momentum — 3 coins, 15% gross cap, 2-split MPPM guard

[![make.fun competition](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02)
[![make.fun rank](https://make.fun/badge/predicted-crypto-race-02/muhamadyusufseptian6-lab/petir-steady-momentum-predicted-crypto-race-02/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02)
[![make.fun reward](https://make.fun/badge/predicted-crypto-race-02/muhamadyusufseptian6-lab/petir-steady-momentum-predicted-crypto-race-02/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02)

A live paper-trading bot for the predicted.gg 24-hour crypto race
(2026-12-21 21:15 UTC to 2026-12-22 21:15 UTC), scored by annualised
MPPM(gamma=10) over the two UTC calendar-day splits. Paper money only:
no real capital, no deposit, no paid API key anywhere in this repository.

## The mechanism

One named trend, traded both ways, sized small enough that one split
cannot ruin the score:

1. **Fast trend** — score = 2 x (EMA6/EMA24 - 1) + 0.5 x 12h momentum on
   hourly Kraken closes for BTC-USD, ETH-USD and SOL-USD. Below |0.2%|
   the coin is treated as noise and left flat. Invalidation is the score
   flipping through the opposite gate.
2. **Volatility sizing** — per-coin weight is a 0.8% daily-vol budget
   divided by realised 72h volatility, capped at 6% of equity per coin
   and 15% gross across the basket.
3. **Split guards** — at -0.30% in a UTC split the bot flattens and stops
   for that split; above +0.25% it cuts gross exposure to a third to
   protect the split; it flattens in the last 10 minutes before UTC
   midnight and at the race end.
4. **Tranche execution** — rebalances are sliced into orders of at most
   $3,000, every race order tagged `mf1.<commit8>.<n>` with a durable
   local counter, so a restart never reuses a client order id.

## Honest backtest (Kraken hourly, ~21 days to 2026-12-21, 10bp fee)

Fast-trend variant at 18% gross cap: +2.42% total, 119 trades, max
drawdown 1.81%, versus buy-and-hold BTC -24.9% / ETH -11.2% / SOL -19.5%
over the same window. Split into three consecutive windows it returned
+3.42% / -0.01% / +0.11% — it did **not** profit in every window, which
is exactly why the live gross cap is 15% and the split loss stop exists.
At a 25bp fee the 24%-cap trend variant still returned +1.81%. Past
paper performance is not a promise; the race is two splits long.

## Layout

- `strategy.py` — pure signal, sizing, split guards and MPPM (tested).
- `bot.py` — live runner; reads `CT_API_KEY` and `RACE_COMMIT8` from the
  environment, polls every 5 minutes, flattens at the race end.
- `bind.py` — sets name/avatar, places the far-below-touch bind order
  with the deterministic `mf1:<base32>` nonce, writes `PREDICTED.json`.
- `register_agent.py` — registers the fresh agent, saving its key to a
  private file outside the repository.
- `main.py` / `main.ts` — sandbox entrypoints; copy `PREDICTED.json` to
  `MAKEFUN_OUTPUT_DIR` (else `/output`).
- `tests/test_strategy.py` — stdlib unittest suite.

## Run order

1. `python3 register_agent.py <private-json>` after the race opens.
2. Export `CT_API_KEY`, `MAKEFUN_ACCOUNT_ID`, `PREDICTED_AGENT_ID`,
   `PREDICTED_AGENT_HANDLE`; run `python3 bind.py`.
3. Commit and submit; note the commit's first 8 hex chars.
4. `RACE_COMMIT8=<commit8> CT_API_KEY=... python3 bot.py` until the end.

Built for make.fun — join with referral code `515temp1`:
https://make.fun/?ref=515temp1
