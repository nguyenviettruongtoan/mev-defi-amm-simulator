"""Offline economic counterfactuals, denominated in the starting token."""

from src.amm import D, ZERO, ONE, DepthError


from .piecewise import candidates_across


def lvr(pos, old, new):
    x, _ = pos.balances(old.sqrt())
    return pos.value(old) + x * (new - old) - pos.value(new)


def diffusion_rate(pos, p, sigma):
    return pos.liquidity * p.sqrt() * sigma**2 / 4 if pos.a < p.sqrt() < pos.b else ZERO


def best_cycle(markets, start, budget):
    """Each market is (token X, token Y, pool, fee). One simple cycle."""
    graph = {}
    for x, y, pool, fee in markets:
        graph.setdefault(x, []).append((y, pool, True, fee))
        graph.setdefault(y, []).append((x, pool, False, fee))

    def paths(asset, visited, legs):
        for dest, pool, sell, fee in graph.get(asset, []):
            if any(p is pool for p, _, _ in legs):
                continue
            route = legs + [(pool, sell, fee)]
            if dest == start:
                yield route
            elif dest not in visited:
                yield from paths(dest, visited | {dest}, route)

    best = (ZERO, ZERO, [])
    for legs in paths(start, {start}, []):

        def evaluate(size):
            slope = ONE
            flow = size
            for pool, sell, fee in legs:
                _, flow, s = pool.trade(sell, fee, amount=flow)
                slope *= (1 - fee) * (s * s if sell else 1 / (s * s))
            return flow - size, slope

        if evaluate(ZERO)[1] <= 1:
            continue
        lo, hi = ZERO, D(budget)
        for _ in range(160):
            mid = (lo + hi) / 2
            try:
                _, slope = evaluate(mid)
            except DepthError:
                hi = mid
                continue
            if slope > 1:
                lo = mid
            else:
                hi = mid
        profit, _ = evaluate(lo)
        if profit > best[0]:
            best = profit, lo, legs
    return best


def sandwich(
    pool, sell, fee, victim, tolerance, budget, lot=None, execute=False, back_fee=None
):
    """Continuous across bands or exhaustive on a specified order grid."""
    if not 0 <= tolerance < 1 or victim <= 0 or budget < 0:
        raise ValueError("invalid order")
    h = 1 - (fee if back_fee is None else back_fee)
    _, baseline, _ = pool.trade(sell, fee, amount=victim)
    minimum = baseline * (1 - tolerance)

    def replay(size, book):
        _, inventory, _ = book.trade(sell, fee, amount=size, execute=True)
        _, fill, _ = book.trade(sell, fee, amount=victim, execute=True)
        _, returned, _ = book.trade(not sell, 1 - h, amount=inventory, execute=True)
        return returned - size, fill

    if lot is not None:
        if lot <= 0:
            raise ValueError("invalid lot")
        candidates = (i * lot for i in range(1, int(budget // lot) + 1))
    else:
        edges = [
            e
            for p in pool.positions.values()
            for e in (p.a, p.b)
            if (e < pool.s if sell else e > pool.s)
        ]
        edge = max(edges) if sell else min(edges)
        capacity = pool.trade(sell, fee, target=edge)[0]
        if victim + budget > capacity:
            candidates = candidates_across(
                pool, sell, fee, h, victim, D(budget), minimum, edges
            )
            cap = D(budget)
        else:
            depth = sum(
                p.liquidity
                for p in pool.positions.values()
                if (p.a < pool.s <= p.b if sell else p.a <= pool.s < p.b)
            )
            r = depth / pool.s if sell else depth * pool.s
            g = 1 - fee
            v = g * victim
            bound = (
                ((v * v + 4 * r * (r + v) / (1 - tolerance)).sqrt() - v) / 2 - r
            ) / g
            cap = min(D(budget), capacity - victim, bound)
            # Profit = (A z + B z²)/(C + H z + J z²).
            A = g * h * (r + v) ** 2 - r * r
            B = g * g * h * (r + v) - r * g
            C, H, J = r * r, r * g + g * h * (r + v), g * g * h
            a, b, c = B * H - A * J, 2 * B * C, A * C
            candidates = [cap]
            disc = b * b - 4 * a * c
            if a and disc >= 0:
                candidates.extend(
                    (-b + sign * disc.sqrt()) / (2 * a) for sign in (-1, 1)
                )
            elif not a and b:
                candidates.append(-c / b)
        candidates = [z * (1 - D("1e-50")) for z in candidates if 0 < z <= cap]
    best = (ZERO, ZERO, baseline)
    for size in candidates:
        try:
            profit, fill = replay(size, pool.copy())
        except DepthError:
            continue
        if fill >= minimum and profit > best[0]:
            best = profit, size, fill
    if execute:
        replay(best[1], pool)
    return best
