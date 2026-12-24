"""Matched treatment rules. Withdrawn tokens and collected fees remain in LP wealth."""

from collections import deque
from src.amm import D, ONE, ZERO

ORACLES = ("Spot", "TWAP5", "TWAP15")
THRESHOLD = D("-0.0001")
EXIT = D(".4")


class Oracle:
    def __init__(self, kind, assets):
        if kind not in ORACLES:
            raise ValueError(kind)
        self.window = 1 if kind == "Spot" else int(kind[4:])
        self.closes = {
            k: deque([ONE] * (self.window - 1), maxlen=self.window - 1) for k in assets
        }

    def quote(self, spots):
        if self.window == 1:
            return None
        return {
            k: (sum(self.closes[k]) + price) / self.window for k, price in spots.items()
        }

    def close(self, pools):
        for k, pool in pools.items():
            self.closes[k].append(pool.price)


class Flight:
    def __init__(self, capital):
        self.capital = capital
        self.recent = deque(maxlen=5)
        self.minute = 0
        self.held = {}
        self.collected = {}

    def observe(self, minute, excess, pools):
        self.recent.append(excess)
        if (
            self.minute
            or len(self.recent) < 5
            or sum(self.recent) >= THRESHOLD * self.capital
        ):
            return
        self.minute = minute
        for k, pool in pools.items():
            for i, pos in pool.positions.items():
                key = f"{k}-{i}"
                self.collected[key] = pos.fee_x, pos.fee_y
                self.held[key] = pool.burn(i, pos.liquidity * EXIT)

    def wealth(self, key, pos, s, mark):
        x, y = pos.balances(s)
        held_x, held_y = self.held.get(key, (ZERO, ZERO))
        fx, fy = self.collected.get(key, (ZERO, ZERO))
        fees = (pos.fee_x + fx) * mark + pos.fee_y + fy
        nav = (x + held_x + pos.fee_x) * mark + y + held_y + pos.fee_y
        return fees, nav
