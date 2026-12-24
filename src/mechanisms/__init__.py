from src.amm import D, ZERO

POLICIES = ("Static", "Adaptive", "Directional", "Batch")
BASE = D(".003")


def fee(policy, sell, ret, vol):
    if policy == "Adaptive":
        return BASE + min(D(".017"), vol / 2)
    if policy == "Directional" and (ret < 0 if sell else ret > 0):
        return BASE + min(D(".017"), abs(ret) / 2)
    return BASE


def align(pool, mark, fees):
    sell = pool.price > mark
    f = fees[sell]
    target = (mark / (1 - f) if sell else mark * (1 - f)).sqrt()
    if target >= pool.s if sell else target <= pool.s:
        return ZERO
    paid, out, _ = pool.trade(sell, f, target=target, execute=True)
    return out - paid * mark if sell else out * mark - paid


def batch(pool, x, y, fee=BASE):
    """Uniform Y/X price. Cross opposing inputs and send the residual to the AMM."""
    if x <= 0 or y <= 0:
        raise ValueError("two positive sides required")
    sell = x * pool.price > y
    large, small = (x, y) if sell else (y, x)
    # residual output / residual = small / (large - residual)
    lo, hi = ZERO, large
    for _ in range(100):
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
