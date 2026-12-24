import csv
import math
import random
from pathlib import Path
from src.amm import Pool, D, ZERO, ONE
from src.lending import Loan, unwind
from src.mechanisms import POLICIES, align, fee, batch
from src.mev import sandwich, lvr, diffusion_rate

BANDS = [(-60000, 30000, 1500000), (-7000, 4000, 900000), (-1800, 1800, 1200000)]
ASSETS = ("ETH", "BTC")
SCENARIOS = ("Jump", "Crash")


def market():
    pool = Pool()
    for i, band in enumerate(BANDS):
        pool.mint(i, *band)
    return pool


def number(x):
    return D(str(x))


def path(rng, scenario):
    steps = []
    for _ in range(60):
        common = rng.gauss(0, 1)
        jump = rng.gauss(-0.025, 0.05) if rng.random() < 0.04 else 0
        steps.append(
            [
                0.008 * (0.8 * common + 0.6 * rng.gauss(0, 1)) - 0.008**2 / 2 + jump
                for _ in ASSETS
            ]
        )
    drift = [
        (math.log(0.6) - sum(x[i] for x in steps)) / 60 if scenario == "Crash" else 0
        for i in range(2)
    ]
    prices = [ONE, ONE]
    for minute, step in enumerate(steps, 1):
        prices = [p * number(math.exp(dx + d)) for p, dx, d in zip(prices, step, drift)]
        if minute == 60 and scenario == "Crash":
            prices = [D(".6")] * 2
        yield dict(zip(ASSETS, prices))


def run(seed, scenario, policy):
    rng = random.Random(seed)
    pools = {k: market() for k in ASSETS}
    loans = []
    for _ in range(400):
        value = D(rng.randint(700, 2200))
        share = number(rng.uniform(0.1, 0.9))
        loans.append(
            Loan(
                dict(ETH=value * share, BTC=value * (1 - share)),
                value * number(rng.uniform(0.38, 0.76)),
            )
        )
    initial = sum(
        pos.value(ONE) for pool in pools.values() for pos in pool.positions.values()
    )
    old = dict.fromkeys(ASSETS, ONE)
    variance = dict.fromkeys(ASSETS, ZERO)
    losses = {}
    theory = {}
    arb = attack = slip = volume = bad = ZERO
    count = 0
    history = []
    for minute, marks in enumerate(path(rng, scenario), 1):
        sell_fees = {}
        for k, pool in pools.items():
            mark = marks[k]
            ret = mark / old[k] - 1
            variance[k] = D(".85") * variance[k] + D(".15") * ret**2
            fees = {
                side: fee(policy, side, ret, variance[k].sqrt())
                for side in (True, False)
            }
            sell_fees[k] = fees[True]
            for i, pos in pool.positions.items():
                key = f"{k}-{i}"
                losses[key] = losses.get(key, ZERO) + lvr(pos, old[k], mark)
                theory[key] = theory.get(key, ZERO) + diffusion_rate(
                    pos, old[k], D(".008")
                )
            arb += align(pool, mark, fees)
            x, y = D(rng.randint(1000, 20000)), D(rng.randint(1000, 20000))
            if policy == "Batch":
                received_y, received_x = batch(pool, x, y)
            else:
                fills = []
                for side, size in [(True, x), (False, y)]:
                    args = (pool, side, fees[side], size, D(".008"), D(15000))
                    profit, _, fill = sandwich(
                        *args, execute=True, back_fee=fees[not side]
                    )
                    attack += profit * (mark if side else ONE)
                    fills.append(fill)
                received_y, received_x = fills
            slip += x * mark + y - received_y - received_x * mark
            volume += x * mark + y
            arb += align(pool, mark, fees)

        def record(wave):
            history.append(
                dict(
                    seed=seed,
                    scenario=scenario,
                    policy=policy,
                    minute=minute,
                    wave=wave,
                    external=marks["ETH"],
                    spot=spots["ETH"],
                    btc=spots["BTC"],
                    closed=count,
                    debt=bad,
                )
            )

        spots = {k: p.price for k, p in pools.items()}
        record(0)
        for wave, (n, loss, spots) in enumerate(unwind(loans, pools, sell_fees), 1):
            count += n
            bad += loss
            record(wave)
        old = marks
    fees_total = nav = ZERO
    positions = []
    for k, pool in pools.items():
        for i, pos in pool.positions.items():
            key = f"{k}-{i}"
            x, y = pos.balances(pool.s)
            income = pos.fee_x * marks[k] + pos.fee_y
            fees_total += income
            nav += x * marks[k] + y + income
            positions.append(
                dict(
                    seed=seed,
                    scenario=scenario,
                    policy=policy,
                    lp=key,
                    fees=income,
                    lvr=losses[key],
                    diffusion=theory[key],
                )
            )
    loss = sum(losses.values())
    return (
        dict(
            seed=seed,
            scenario=scenario,
            policy=policy,
            net_bp=(fees_total - loss) * 10000 / initial,
            nav_pct=(nav / initial - 1) * 100,
            slip_bp=slip * 10000 / volume,
            mev=arb + attack,
            arbitrage=arb,
            sandwich=attack,
            debt=bad,
            closed=count,
            lvr=loss,
            fees=fees_total,
        ),
        history,
        positions,
    )


def generate(seeds=12):
    groups = [[], [], []]
    for scenario in SCENARIOS:
        for seed in range(seeds):
            for policy in POLICIES:
                summary, history, positions = run(seed, scenario, policy)
                groups[0].append(summary)
                groups[1].extend(history)
                groups[2].extend(positions)
    Path("reports").mkdir(exist_ok=True)
    for name, rows in zip(("runs", "waves", "positions"), groups):
        with open(f"reports/{name}.csv", "w") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    return groups


if __name__ == "__main__":
    generate()
