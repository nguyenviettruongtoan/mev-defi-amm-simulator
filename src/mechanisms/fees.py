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
