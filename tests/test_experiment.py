from decimal import getcontext, localcontext

import numpy as np
import pytest
from hypothesis import given, strategies as st

from src.amm import D, ONE, root
from src.experiment import Oracle, Flight
from src.inference import holm
from src.simulation import matched, market, run


def test_precision_isolation():
    assert getcontext().prec == 72
    with localcontext() as context:
        context.prec = 32
        fast = root(716)
    assert len(root(716).as_tuple().digits) == 72
    assert abs(fast - root(716)) < D("1e-31")


@given(
    st.sampled_from([5, 15]), st.lists(st.integers(1, 500), min_size=15, max_size=30)
)
def test_oracle_lag(width, prices):
    feed = Oracle(f"TWAP{width}", ["X"])
    observed = [ONE] * (width - 1)
    pool = market()
    for n in prices:
        pool.s = D(n) / 100
        observed.append(pool.price)
        assert feed.quote({"X": pool.price})["X"] == sum(observed[-width:]) / width
        feed.close({"X": pool})


def test_exit_preserves_inventory_and_fees():
    pool = market()
    pool.trade(True, D(".003"), amount=D(1000), execute=True)
    flight = Flight(D(10000))

    def balances():
        return [
            flight.wealth(f"X-{i}", p, pool.s, D(".72"))
            for i, p in pool.positions.items()
        ]

    initial = balances()
    depth = pool.positions[0].liquidity
    for minute in range(1, 10):
        flight.observe(minute, D(-1), {"X": pool})
        if minute < 5:
            assert not flight.minute
    assert flight.minute == 5
    assert pool.positions[0].liquidity == D(".6") * depth
    for before, after in zip(initial, balances()):
        assert before[0] == after[0]
        assert abs(before[1] - after[1]) < D("1e-60")


@pytest.mark.parametrize("policy", ["Static", "Batch"])
def test_panel_against_uncached_high_precision(policy):
    rows = matched((3, "Extreme", policy))
    for row, history, _ in rows:
        precise, _, _ = run(3, "Extreme", policy, row["oracle"], bool(row["flight"]))
        for key in (
            "mev",
            "debt",
            "net_bp",
            "nav_pct",
            "slip_bp",
            "closed",
            "exit_minute",
            "healthy",
        ):
            assert abs(row[key] - precise[key]) < D("1e-13")
        assert row["debt"] > 0
        assert history[-1]["external"] == D(".4")
        if row["oracle"] != "Spot":
            assert row["secondary"] == 0
        assert sum(h["wave"] == 0 for h in history) == 60


def test_holm_adjustment_per_column():
    p = np.array([[0.01, 0.5], [0.04, 0.1], [0.02, 0.2]])
    np.testing.assert_allclose(holm(p), [[0.03, 0.5], [0.04, 0.3], [0.04, 0.4]])
