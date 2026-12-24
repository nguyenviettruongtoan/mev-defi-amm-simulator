"""Continuous-token v3 arithmetic. All prices are Y per X."""

from decimal import Decimal as D, getcontext
from functools import lru_cache
from dataclasses import dataclass, replace

getcontext().prec = 72
ZERO = D(0)
ONE = D(1)


@lru_cache(None)
def root(tick):
    if not isinstance(tick, int) or abs(tick) > 887272:
        raise ValueError("invalid tick")
    return (D("1.0001") ** tick).sqrt()


def tick_at(s):
    lo, hi = -887272, 887272
    if not root(lo) <= s <= root(hi):
        raise ValueError("outside tick domain")
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if root(mid) <= s:
            lo = mid
        else:
            hi = mid - 1
    return lo


@dataclass
class Position:
    a: D
    b: D
    liquidity: D
    fee_x: D = ZERO
    fee_y: D = ZERO

    def balances(self, s):
        t = min(self.b, max(self.a, s))
        return self.liquidity * (1 / t - 1 / self.b), self.liquidity * (t - self.a)

    def value(self, p):
        x, y = self.balances(p.sqrt())
        return p * x + y


class DepthError(ValueError):
    pass


class Pool:
    def __init__(self, s=ONE):
        tick_at(s)
        self.s = D(s)
        self.positions = {}

    @property
    def price(self):
        return self.s * self.s

    def mint(self, key, low, high, liquidity):
        if key in self.positions or low >= high or liquidity <= 0:
            raise ValueError("invalid mint")
        pos = Position(root(low), root(high), D(liquidity))
        self.positions[key] = pos
        return pos.balances(self.s)

    def burn(self, key, amount=None):
        pos = self.positions[key]
        size = pos.liquidity if amount is None else D(amount)
        if not 0 < size <= pos.liquidity:
            raise ValueError("invalid burn")
        x, y = replace(pos, liquidity=size).balances(self.s)
        pos.liquidity -= size
        if not pos.liquidity:
            del self.positions[key]
        payout = x + pos.fee_x, y + pos.fee_y
        pos.fee_x = pos.fee_y = ZERO
        return payout

    def copy(self):
        clone = Pool(self.s)
        clone.positions = {k: replace(v) for k, v in self.positions.items()}
        return clone

    def trade(self, sell_x, fee, *, amount=None, target=None, execute=False):
        """Either exact input or target root. Return gross spent, output and final root."""
        if (amount is None) == (target is None) or not ZERO <= fee < ONE:
            raise ValueError("specify one limit and a valid fee")
        if amount is not None and amount < 0:
            raise ValueError("negative input")
        s = self.s
        if target is not None and (target > s if sell_x else target < s):
            raise ValueError("wrong direction")
        edges = sorted(
            {
                v
                for p in self.positions.values()
                for v in (p.a, p.b)
                if (v < s if sell_x else v > s)
            },
            reverse=sell_x,
        )
        gross = out = ZERO
        credits = []
        for edge in edges:
            if gross == amount or s == target:
                break
            active = [
                p
                for p in self.positions.values()
                if (p.a < s <= p.b if sell_x else p.a <= s < p.b)
            ]
            depth = sum(p.liquidity for p in active)
            if not depth:
                break
            end = edge
            if target is not None:
                end = max(edge, target) if sell_x else min(edge, target)
            cost = depth * (1 / end - 1 / s if sell_x else end - s) / (1 - fee)
            partial = amount is not None and cost > amount - gross
            if partial:
                cost = amount - gross
                step = cost * (1 - fee) / depth
                end = 1 / (1 / s + step) if sell_x else s + step
            out += depth * (s - end if sell_x else 1 / s - 1 / end)
            if execute:
                credits.extend((p, cost * fee * p.liquidity / depth) for p in active)
            gross = amount if partial else gross + cost
            s = end
        if (amount is not None and gross != amount) or (
            target is not None and s != target
        ):
            raise DepthError("insufficient contiguous liquidity")
        if execute:
            self.s = s
            for p, credit in credits:
                if sell_x:
                    p.fee_x += credit
                else:
                    p.fee_y += credit
        return gross, out, s
