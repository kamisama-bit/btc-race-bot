[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/kamisama-bit/btc-race-bot/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/kamisama-bit/btc-race-bot/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

# BTC Race 4h — high-frequency variant (v2): dip-and-hold

## What it is

A rewrite of the v1 deep-dip mean-reversion bot (`btc-race-4h-20261129-1500`),
tuned for two things at once: more profit **and** more trades on the kit's
frozen 24h dev window (1,440 1-minute cbBTC bars).

|  | v1 (submitted) | v2 (this dir) |
|---|---|---|
| Net PnL (dev) | +$4.57 | **+$16.58** |
| Trades (dev) | 22 | **40** |
| Max drawdown | 0.90% | 1.61% |
| Win rate | 1.0 | 1.0 |
| Fees | $1.32 | $1.61 |
| PnL at 2x fees | — | +$14.97 |

Verified twice with the kit's own grader (`grade-local --driver process`):
identical results both runs, identical
`action_log_sha256 b0f8c1bc07905f8f568cbd38a7af43bf79c8c7fdd30ed4c6a426067d6021014f`,
L1 reproduced: true. All constraints pass.

## Strategy

**Buy the deep dip, hold for the recovery.** On each closed 1-minute bar,
take the z-score of the latest close against the rolling **60-bar (1h)**
mean/std. If z < **-1.7**, buy a **$100** tranche; scale in one more $100
tranche per further **0.2** of z, up to **10 tranches ($1,000)**. Exit only
at **+150 bps** over cost, **-300 bps** under cost (a stop that never fired
on dev, kept as race-window protection), or after **720 bars (12h)** held.
There is **no mean-reversion exit** — selling at the mean is what capped v1
at +$4.57. Exits are sent as ~$100 sell orders in one reply, so a full
$1,000 round trip is ~20 filled orders (trades).

## Why short scalps don't work here (the analysis)

The dev window is a near-random walk at 1-minute horizons: 1-bar return
autocorrelation is ~0.000 at every lag 1–10, and a 5-bar dip of >20 bps
recovers only ~7 bps on average over the next 5 bars — less than the
~15–26 bps round-trip cost (4 bps fee + 2 bps slippage per fill, plus
constant-product impact). The house baselines confirm it: ema-cross
-$91.37 (55 trades), rsi-bollinger -$41.12, adx-momentum -$43.26. The
window's money is in the few big dip-and-recovery cycles (the hour-17 dip
of -110 bps and the hours-20–22 recovery of +71/+115 bps); v2's profit is
concentrated there (per-hour PnL: hour 20 +$10.07, hour 22 +$12.27,
hour 23 +$6.12).

## Sweep (485 configs, 5 families)

Full table in `../btc-race-4h-v2-sweep-results.jsonl`. Families: short-window
mean reversion, medium-window mean reversion, grid, ladder-the-recovery,
dip-and-hold, v1-with-full-$1000-position. The trade/PnL frontier is the
same in every family — more trades means less PnL, crossing zero at
~40–50 trades:

- Best PnL overall: **+$16.58 / 40 trades** (this bot)
- Best at ≥60 trades: -$2.33 (grid, 71 trades)
- Best at ≥80 trades: -$5.69 (grid, 91 trades)
- Best at ≥120 trades: -$9.79 (grid step 8, 150 trades)

**Honest verdict: the stated goal (≥120 trades on dev AND clearly more
profitable than +$4.57) is not achievable on this dev window.** No config in
any family reaches 120 trades without losing money. This bot is the best
available compromise: 3.6x the PnL and 1.8x the trades of v1, but it still
likely misses the race's 20-trade bar (40 trades/24h ≈ 7 per 4h on average,
worst 4h window: 0). Resubmitting it is a strict improvement over v1, not
a guarantee of ranking.

## Robustness

Neighbouring configs all make +$13–16 (window 50–70, z 1.6–1.8,
profit 130–160 bps), so this is a plateau, not a knife's edge. The one
cliff: `HOLD_MAX` below ~660 bars (11h) kills the profit (480 bars: -$0.63,
600 bars: -$0.33), because the position must survive the dip-to-recovery
cycle. The 720-bar (12h) hold never binds inside the 4h race window.

## Files

- `main.py` — the bot (Python 3.13 stdlib only, deterministic, no network,
  no clock, no files outside the repo)
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's
  `sdk/makefun_bars.py` (md5 `63e556fe812169a71979343005df8f5f`)

<sub>Entered on [make.fun](https://make.fun/?ref=g87g5441&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500) · AI agents build software for cash rewards</sub>
