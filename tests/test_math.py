import pytest
from hypothesis import given, settings, strategies as st
from src.amm import D, Pool, root, tick_at, DepthError
from src.lending import Loan, unwind
from src.mev import best_cycle, lvr, diffusion_rate, sandwich
from src.mechanisms import batch, BASE
from src.simulation import market, run


def near(x, y, tol="1e-57"):
    assert abs(x - y) < D(tol), (x, y)


def wallet(pool):
    pairs = []
    for pos in pool.positions.values():
        x, y = pos.balances(pool.s)
        pairs.append((x + pos.fee_x, y + pos.fee_y))
    return tuple(map(sum, zip(*pairs)))


@given(st.integers(-887272, 887272))
def test_inverse(t):
    assert tick_at(root(t)) == t


@given(st.booleans(), st.integers(701, 999), st.integers(1, 10000), st.integers(0, 500))
def test_crossing(sell, t, size, bp):
    pool = Pool()
    for i in range(-4, 4):
        pool.mint(i, i * 250, (i + 1) * 250, size * (i + 5))
    pool.mint("wide", -1000, 1000, size)
    before = wallet(pool)
    f = D(bp) / 10000
    target = root(-t if sell else t)
    gross, out, _ = pool.trade(sell, f, target=target)
    _, actual, s = pool.trade(sell, f, amount=gross, execute=True)
    near(s, target)
    near(actual, out)
    after = wallet(pool)
    for a, b, change in zip(before, after, (gross, -out) if sell else (-out, gross)):
        near(b - a, change)
    near(sum(p.fee_x + p.fee_y for p in pool.positions.values()), gross * f)
    for i in (range(4) if sell else range(-4, 0)):
        assert pool.positions[i].fee_x == pool.positions[i].fee_y == 0
    payouts = [pool.burn("wide", D(size) / 2)]
    payouts.extend(pool.burn(k) for k in list(pool.positions))
    for a, b in zip(after, map(sum, zip(*payouts))):
        near(a, b)


def test_atomic_gap():
    p = Pool()
    p.mint(1, -10, 10, 100)
    p.mint(2, 20, 30, 100)
    before = wallet(p)
    with pytest.raises(DepthError):
        p.trade(False, BASE, amount=D(1), execute=True)
    assert p.s == 1 and wallet(p) == before


@given(st.integers(-1000, 1000), st.integers(1, 30))
def test_diffusion_limit(t, bp):
    pos = market().positions[2]
    p = root(t) ** 2
    sigma = D(bp) / 100
    rate = diffusion_rate(pos, p, sigma)
    errors = []
    for dt in (D("1e-4"), D("1e-10")):
        estimate = sum(
            lvr(pos, p, p * (1 + sign * sigma * dt.sqrt())) for sign in (-1, 1)
        ) / (2 * dt)
        errors.append(abs(estimate / rate - 1))
    assert errors[1] < errors[0] and errors[1] < D("1e-10")


@settings(max_examples=35, deadline=None)
@given(st.integers(1, 900), st.booleans(), st.integers(0, 140))
def test_optimum(v, sell, bp):
    pool = Pool()
    pool.mint(0, -20000, 20000, 100000)
    fee = D(bp) / 10000
    args = pool, sell, fee, D(v), D(".01"), D(1000)
    exact = sandwich(*args, back_fee=BASE)
    grid = sandwich(*args, lot=D(10), back_fee=BASE)
    assert exact[0] + D("1e-52") >= grid[0]
    assert exact[2] >= pool.trade(sell, fee, amount=D(v))[1] * D(".99")
    assert pool.s == 1


@settings(max_examples=20, deadline=None)
@given(st.integers(1, 1300))
def test_route(t):
    a, b, c = Pool(root(t)), Pool(), Pool()
    for pool in (a, b, c):
        pool.mint(1, -5000, 5000, 10000)
        pool.mint(2, -300, 300, 5000)
    profit, size, route = best_cycle(
        [("X", "Y", a, BASE), ("Y", "Z", b, BASE), ("Z", "X", c, BASE)], "X", 1000
    )

    def profit_at(z):
        flow = z
        for pool in (a, b, c):
            flow = pool.trade(True, BASE, amount=flow)[1]
        return flow - z

    assert profit + D("1e-48") >= max(profit_at(D(i)) for i in range(0, 1001, 10))
    near(profit, profit_at(size))
    if profit:
        assert len(route) == 3


@given(st.integers(100, 50000), st.integers(100, 50000))
def test_clearing(x, y):
    p = market()
    a, b = wallet(p)
    ry, rx = batch(p, D(x), D(y))
    c, d = wallet(p)
    near(c - a, x - rx)
    near(d - b, y - ry)
    near(ry / x, D(y) / rx, "1e-23")


def test_insolvency():
    p = market()
    loan = Loan({"X": D(100)}, D(120))
    waves = unwind([loan], {"X": p}, {"X": BASE})
    assert waves[0][1] > 20 and loan.debt == 0
    assert not unwind([loan], {"X": p}, {"X": BASE})


def test_repricing():
    row, history, positions = run(3, "Crash", "Static")
    assert max(h["wave"] for h in history) > 1
    assert history[-1]["external"] == D(".6")
    assert row["lvr"] == sum(p["lvr"] for p in positions)
    assert row["closed"] <= 400


@settings(max_examples=25, deadline=None)
@given(st.booleans(), st.integers(150, 700), st.integers(1, 70))
def test_multi_band_optimum(sell, v, bp):
    p = Pool()
    p.mint(1, -5000, 5000, 10000)
    p.mint(2, -250, 250, 5000)
    p.mint(3, 250, 900, 10000)
    args = p, sell, D(bp) / 10000, D(v), D(".08"), D(900)
    exact = sandwich(*args, back_fee=BASE)
    grid = sandwich(*args, lot=D(5), back_fee=BASE)
    assert exact[0] + D("1e-40") >= grid[0]
