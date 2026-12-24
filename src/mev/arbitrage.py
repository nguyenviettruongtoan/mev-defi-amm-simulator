from src.amm import D, ZERO, ONE, DepthError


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
