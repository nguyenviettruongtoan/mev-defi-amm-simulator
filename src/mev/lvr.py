from src.amm import ZERO


def lvr(pos, old, new):
    x, _ = pos.balances(old.sqrt())
    return pos.value(old) + x * (new - old) - pos.value(new)


def diffusion_rate(pos, p, sigma):
    return pos.liquidity * p.sqrt() * sigma**2 / 4 if pos.a < p.sqrt() < pos.b else ZERO
