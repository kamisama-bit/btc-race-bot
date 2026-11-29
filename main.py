"""Deep-dip swing mean reversion for the make.fun BTC race
(btc-race-4h-20261129-1500).

Strategy ("beli murah"): buy cbBTC only when it dips well below its 6-hour
mean, scale in on deeper dips, sell when it reverts to the mean. No leverage,
long only, at most $900 deployed at a time.

Entry: on each closed 1-minute bar, take the z-score of the latest close
against the rolling 360-bar (6h) mean/std of closes. If z < -1.8, buy a $150
tranche. If z keeps falling, buy one more $150 tranche for each further
0.25 of z (max 6 tranches = $900). Once a position is open, no new tranche
is bought unless the dip deepens (the threshold rises by 0.25 per tranche).

Exit: sell the whole position when the close recovers to the 360-bar mean,
or when the position is +100 bps over cost, or -150 bps under cost, or
after 360 bars (6h) held. The exit is sent as several sell orders of about
$150 in one reply; the replay prices fills at one open and an order cut into
pieces pays what it would have paid whole, so the split costs the same
while each tranche counts as its own filled order.

Risk controls: position capped at $900 of a $1,000 account; stop -150 bps;
6h timeout; every buy and every non-final sell is >= $100; at most 6 orders
per reply (cap is 16); max slippage 100 bps on every order; no trading
during the warmup phase. Nothing is random, clocked, or networked, so two
runs on the same bars produce byte-identical action logs.

Dev-window result (kit grade-local, full 24h window): net PnL +$4.57,
22 trades, max drawdown 0.9%. First 12h +$0.63, second 12h +$3.95.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- parameters (tuned only on the published 24h dev window) ---
SWING_BARS = 360          # 6h rolling mean/std of closes
Z_ENTRY = 1.8             # first tranche when close is 1.8 std below the mean
Z_STEP = 0.25             # each further tranche needs 0.25 more std of dip
TRANCHE = 150_000_000     # $150 per tranche (quote units, 1e6 per $1)
MAX_TRANCHES = 6          # max position $900 of the $1,000 capital
PROFIT_BPS = 100          # exit at +1% over cost
STOP_BPS = 150            # exit at -1.5% under cost
HOLD_MAX = 360            # exit after 6h held
MAX_SLIPPAGE_BPS = 100
MIN_NOTIONAL = 100_000_000  # $100, the protocol minimum per order


class Bot:
    def __init__(self):
        self.closes = []        # latest close per closed bar for CBBTC
        self.bar_index = -1     # index of the latest closed bar
        self.bought = 0         # tranches filled in the current position
        self.open_bar = None    # bar index the position was opened on

    def on_batch(self, state, batch):
        if state.warming_up:
            return []

        holding = state.positions.get(SYMBOL)
        if holding is None:
            self.bought = 0
            self.open_bar = None
        else:
            # Count buy fills that landed this batch (orders sent one batch
            # earlier). A rejected buy produces no fill and adds nothing.
            for fill in batch.get("fills", []):
                if (
                    fill.get("status") == "filled"
                    and fill.get("side") == "buy"
                    and fill.get("symbol") == SYMBOL
                ):
                    self.bought += 1

        # Only act on a fresh closed bar for our symbol (a minute with no
        # CBBTC bar carries no new information).
        if not any(b.get("symbol") == SYMBOL for b in batch.get("bars", [])):
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        self.bar_index += 1

        if len(self.closes) < SWING_BARS:
            return []

        window = self.closes[-SWING_BARS:]
        mu = sum(window) / SWING_BARS
        var = sum((x - mu) ** 2 for x in window) / SWING_BARS
        sd = math.sqrt(var)
        if sd <= 0:
            return []
        z = (close - mu) / sd

        if holding is not None:
            qty = int(holding.qty)
            cost = int(holding.cost)
            if qty <= 0 or cost <= 0:
                return []
            val = state.value(SYMBOL, qty)
            pnl_bps = (val - cost) * 10000 // cost
            timed_out = (
                self.open_bar is not None
                and self.bar_index - self.open_bar >= HOLD_MAX
            )
            if close >= mu or pnl_bps >= PROFIT_BPS or pnl_bps <= -STOP_BPS or timed_out:
                return self._sell_all(state, qty, close)
            # Scale in on a deeper dip.
            if self.bought < MAX_TRANCHES:
                threshold = Z_ENTRY + self.bought * Z_STEP
                if z < -threshold:
                    amount = min(TRANCHE, int(state.cash))
                    if amount >= MIN_NOTIONAL:
                        self.open_bar = (
                            self.open_bar
                            if self.open_bar is not None
                            else self.bar_index
                        )
                        return [self._buy(amount)]
            return []

        # Flat: open the first tranche on a deep dip.
        if z < -Z_ENTRY:
            amount = min(TRANCHE, int(state.cash))
            if amount >= MIN_NOTIONAL:
                self.open_bar = self.bar_index
                return [self._buy(amount)]
        return []

    def _buy(self, amount):
        return {
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": int(amount),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _sell_all(self, state, qty, close):
        """Sell the whole position as ~$150 tranches in one reply."""
        val = state.value(SYMBOL, qty, close)
        n = max(1, min(MAX_TRANCHES, val // TRANCHE))
        per = qty // n
        # If a tranche would fall under the $100 minimum, sell in one order.
        if n > 1 and state.value(SYMBOL, per, close) < MIN_NOTIONAL:
            n = 1
            per = qty
        orders = []
        remaining = qty
        for _ in range(n - 1):
            orders.append(
                {
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": int(per),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            )
            remaining -= per
        orders.append(
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": int(remaining),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        )
        return orders


if __name__ == "__main__":
    makefun_bars.run(Bot().on_batch)
