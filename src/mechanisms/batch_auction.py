from decimal import getcontext
from src.amm import ZERO
from .fees import BASE


def batch(pool, x, y, fee=BASE):
    """Uniform Y/X price. Cross opposing inputs and send the residual to the AMM."""
    if x <= 0 or y <= 0:
        raise ValueError("two positive sides required")
    sell = x * pool.price > y
    large, small = (x, y) if sell else (y, x)
    # residual output / residual = small / (large - residual)
    lo, hi = ZERO, large
    for _ in range(min(100, getcontext().prec * 2)):
        mid = (lo + hi) / 2
        out = pool.trade(sell, fee, amount=mid)[1]
        if out * (large - mid) > small * mid:
            lo = mid
        else:
            hi = mid
    if not lo:
        return y, x
    out = pool.trade(sell, fee, amount=lo, execute=True)[1]
    return (y + out, x - lo) if sell else (y - lo, x + out)
