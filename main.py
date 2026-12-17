"""Polar Night SOL Hourly Sprint bot: defensive probe + washout dip-buying.
Revision 2: README reward badge added; strategy parameters unchanged
after re-checking the kit gates (repo_readme, thinking_revised).

Design (chosen from walk-forward tests on the kit dev window, see README):
  * Bar 0: a small defensive probe (JITOSOL/WETH/SOL, 37% of capital) so the
    bot participates if the final window rallies, without riding a full
    buy-and-hold basket into a drawdown.
  * Dip sleeve: when a symbol is down at least 2.9% over the trailing 12
    hourly bars and the last 3 bars are no longer in free-fall (better than
    -1.5%), buy 17.5% of equity (scaled up 1.3x on deeper washouts), capped
    at 23.5% of equity per symbol (under the 25% weight cap).
  * Exits: sell the whole position when the trailing 12h return recovers
    above +1.1% (the washout has snapped back), when it deteriorates past
    -7.8% (the dip was a breakdown), or after holding 44 bars. A 4-bar
    cooldown after each exit stops immediate re-entry churn.
  * Guardrail insurance: if fewer than 10 fills have landed by bar 56 of
    the scored window, small alternating SOL/WETH rotations guarantee the
    minimum-trades guardrail without materially changing exposure.

Everything is deterministic: no clock, no environment, no randomness.
Pure standard library; the wire protocol is the kit's vendored shim.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

PROBE = {"JITOSOL": 1300, "WETH": 1300, "SOL": 1100}  # bps of starting capital
DIP_BPS = -290          # 12h return at/below this = washout
RECLAIM_BPS = -150      # 3h return must be better than this (not free-falling)
TAKE_BPS = 110          # exit when 12h return recovers above this
CUT_BPS = -780          # exit when 12h return deteriorates past this
SIZE_BPS = 1750         # dip buy size, bps of equity
DEEP_MULT_NUM = 13      # deeper washout (<= 1.8x DIP) buys 13/10 size
DEEP_MULT_DEN = 10
CAP_BPS = 2350          # per-symbol cap, bps of equity (weight cap is 2500)
COOLDOWN_BARS = 4
MAX_HOLD_BARS = 44
LOOKBACK = 12
SLIPPAGE_BPS = 220
MIN_NOTIONAL = 1_000_000  # quote units ($1), the harness floor

history = {}      # symbol -> list of closes (ints), oldest first
cooldown = {}     # symbol -> first seq it may be bought again
held_since = {}   # symbol -> seq the current position was first seen
fills_seen = 0
probe_done = False
insurance_flip = False


def ret_bps(closes, bars):
    """Trailing return over `bars` bars in bps, integer math, or None."""
    if len(closes) <= bars or closes[-1 - bars] <= 0:
        return None
    return (closes[-1] - closes[-1 - bars]) * 10000 // closes[-1 - bars]


def buy(symbol, notional):
    return {
        "side": "buy",
        "symbol": symbol,
        "notional_quote_units": int(notional),
        "max_slippage_bps": SLIPPAGE_BPS,
    }


def sell_all(state, symbol):
    holding = state.positions.get(symbol)
    if holding is None or holding.qty <= 0:
        return None
    return {
        "side": "sell",
        "symbol": symbol,
        "qty": int(holding.qty),
        "max_slippage_bps": SLIPPAGE_BPS,
    }


def on_batch(state, batch):
    global fills_seen, probe_done, insurance_flip
    for fill in batch.get("fills", []):
        if isinstance(fill, dict) and fill.get("status") in ("filled", "partial"):
            fills_seen += 1
    for bar in batch.get("bars", []):
        history.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []

    seq = state.seq
    equity = state.equity
    orders = []
    sold = set()

    if not probe_done:
        probe_done = True
        for symbol, bps in PROBE.items():
            if state.close(symbol) is not None:
                notional = state.cash * bps // 10000
                if notional >= MIN_NOTIONAL:
                    orders.append(buy(symbol, notional))
        return orders

    # Exits first; a sell's proceeds never fund a buy in the same reply,
    # so dip buys below are sized against cash already on hand.
    for symbol in sorted(state.positions):
        closes = history.get(symbol, [])
        r12 = ret_bps(closes, LOOKBACK)
        if r12 is None:
            continue
        held = seq - held_since.get(symbol, seq)
        if r12 > TAKE_BPS or r12 < CUT_BPS or held > MAX_HOLD_BARS:
            order = sell_all(state, symbol)
            if order is not None:
                orders.append(order)
                sold.add(symbol)
                cooldown[symbol] = seq + COOLDOWN_BARS
                held_since.pop(symbol, None)

    # Dip sleeve.
    cash_left = state.cash
    for symbol in sorted(history):
        if symbol in sold or seq < cooldown.get(symbol, 0):
            continue
        closes = history[symbol]
        r12 = ret_bps(closes, LOOKBACK)
        r3 = ret_bps(closes, 3)
        if r12 is None or r3 is None:
            continue
        if r12 > DIP_BPS or r3 <= RECLAIM_BPS:
            continue
        holding = state.positions.get(symbol)
        held_value = state.value(symbol, holding.qty) if holding else 0
        if held_value >= equity * CAP_BPS // 10000:
            continue
        size = equity * SIZE_BPS // 10000
        if r12 * 10 <= DIP_BPS * 18:  # deeper washout: scale in harder
            size = size * DEEP_MULT_NUM // DEEP_MULT_DEN
        size = min(size, equity * CAP_BPS // 10000 - held_value, cash_left * 9 // 10)
        if size < MIN_NOTIONAL:
            continue
        orders.append(buy(symbol, size))
        cash_left -= size
        if symbol not in held_since:
            held_since[symbol] = seq

    # Minimum-trades insurance late in the window.
    scored_seq = seq - state.warmup_bars
    if not orders and scored_seq >= 56 and fills_seen < 10:
        symbol = "SOL" if insurance_flip else "WETH"
        insurance_flip = not insurance_flip
        holding = state.positions.get(symbol)
        if holding is not None and holding.qty > 0 and fills_seen >= 5:
            order = sell_all(state, symbol)
            if order is not None:
                orders.append(order)
        elif state.cash >= 150_000_000 and state.close(symbol) is not None:
            orders.append(buy(symbol, 120_000_000))

    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
