"""Continuous-token v3 arithmetic. All prices are Y per X."""

from decimal import Decimal as D, getcontext
from functools import lru_cache

getcontext().prec = 72
ZERO = D(0)
ONE = D(1)


def root(tick):
    return _root(tick, getcontext().prec)


@lru_cache(8192)
def _root(tick, precision):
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
