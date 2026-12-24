import csv
import gzip
import json
import os
from decimal import localcontext
from concurrent.futures import ProcessPoolExecutor
from src.experiment import Flight, Oracle, ORACLES
import math
import random
from pathlib import Path
from src.amm import Pool, D, ZERO, ONE
from src.lending import Loan, RiskBook, unwind
from src.mechanisms import POLICIES, align, fee, batch
from src.mev import sandwich, lvr, diffusion_rate

BANDS = [(-60000, 30000, 1500000), (-7000, 4000, 900000), (-1800, 1800, 1200000)]
ASSETS = ("ETH", "BTC")
SCENARIOS = ("Jump", "Crash", "Extreme")


def market(scale=ONE):
    pool = Pool()
    for i, band in enumerate(BANDS):
        pool.mint(i, *band[:2], band[2] * scale)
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
    if scenario == "Extreme":
        for i in range(2):
            steps[39][i] += math.log(0.68)
    endpoint = {"Crash": 0.6, "Extreme": 0.4}.get(scenario)
    drift = [
        (math.log(endpoint) - sum(x[i] for x in steps)) / 60 if endpoint else 0
        for i in range(2)
    ]
    prices = [ONE, ONE]
    for minute, step in enumerate(steps, 1):
        prices = [p * number(math.exp(dx + d)) for p, dx, d in zip(prices, step, drift)]
        if minute == 60 and endpoint:
            prices = [number(endpoint)] * 2
        yield dict(zip(ASSETS, prices))


def run(seed, scenario, policy, oracle="Spot", flight=False, cache=None):
    if scenario not in SCENARIOS or policy not in POLICIES:
        raise ValueError("unknown treatment")
    identity = dict(
        seed=seed, scenario=scenario, policy=policy, oracle=oracle, flight=int(flight)
    )
    feed = Oracle(oracle, ASSETS)
    scale = D(".4") if scenario == "Extreme" else ONE
    rng = random.Random(seed)
    pools = {k: market(scale) for k in ASSETS}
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
    book = RiskBook(loans)
    exits = Flight(initial)
    old = dict.fromkeys(ASSETS, ONE)
    variance = dict.fromkeys(ASSETS, ZERO)
    losses = {}
    theory = {}
    arb = attack = slip = volume = bad = ZERO
    count = secondary = max_waves = 0
    history = []
    for minute, marks in enumerate(path(rng, scenario), 1):
        sell_fees = {}
        loss_before = sum(losses.values())
        previous_fees = {
            (k, i): (p.fee_x, p.fee_y)
            for k, pool in pools.items()
            for i, p in pool.positions.items()
        }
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
            # Cache only inside a fixed seed/scenario/policy. At a given minute,
            # orders, marks and fees are common. Fees already earned never affect quotes.
            state = (
                seed,
                scenario,
                policy,
                minute,
                k,
                pool.s,
                pool.positions[0].liquidity,
            )
            if cache is not None and state in cache:
                received_y, received_x, profit_delta, pool.s, credits = cache[state]
                for pos, (fx, fy) in zip(pool.positions.values(), credits):
                    pos.fee_x += fx
                    pos.fee_y += fy
                attack += profit_delta
            else:
                before = attack
                balances = [(p.fee_x, p.fee_y) for p in pool.positions.values()]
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
                if cache is not None:
                    credits = [
                        (pos.fee_x - fx, pos.fee_y - fy)
                        for pos, (fx, fy) in zip(pool.positions.values(), balances)
                    ]
                    cache[state] = (
                        received_y,
                        received_x,
                        attack - before,
                        pool.s,
                        credits,
                    )
            slip += x * mark + y - received_y - received_x * mark
            volume += x * mark + y
            arb += align(pool, mark, fees)

        def record(wave):
            history.append(
                dict(
                    **identity,
                    minute=minute,
                    wave=wave,
                    external=marks["ETH"],
                    spot=spots["ETH"],
                    oracle_eth=(fix or spots)["ETH"],
                    depth=pools["ETH"].positions[0].liquidity,
                    btc=spots["BTC"],
                    closed=count,
                    debt=bad,
                )
            )

        spots = {k: p.price for k, p in pools.items()}
        fix = feed.quote(spots)
        record(0)
        for wave, (n, loss, spots) in enumerate(
            unwind(book, pools, sell_fees, fix, marks), 1
        ):
            if wave > 1:
                secondary += n
            max_waves = max(wave, max_waves)
            count += n
            bad += loss
            record(wave)
        feed.close(pools)
        if flight:
            earned = ZERO
            for (k, i), (fx, fy) in previous_fees.items():
                pos = pools[k].positions[i]
                earned += (pos.fee_x - fx) * marks[k] + pos.fee_y - fy
            exits.observe(minute, earned - (sum(losses.values()) - loss_before), pools)
        old = marks
    fees_total = nav = ZERO
    positions = []
    for k, pool in pools.items():
        for i, pos in pool.positions.items():
            key = f"{k}-{i}"
            income, wealth = exits.wealth(key, pos, pool.s, marks[k])
            fees_total += income
            nav += wealth
            positions.append(
                dict(
                    **identity,
                    lp=key,
                    fees=income,
                    lvr=losses[key],
                    diffusion=theory[key],
                )
            )
    loss = sum(losses.values())
    return (
        dict(
            **identity,
            healthy=book.healthy_exits,
            secondary=secondary,
            max_waves=max_waves,
            exit_minute=exits.minute,
            exited=int(bool(exits.minute)),
            default=int(bad > 0),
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


def matched(args):
    cache = {}
    with localcontext() as ctx:
        ctx.prec = 32
        return [
            run(*args, oracle, flight, cache)
            for oracle in ORACLES
            for flight in (False, True)
        ]


def trajectory(waves):
    # Integer quantization for display only. Full summary statistics use Decimal output.
    return [
        [
            w["minute"],
            w["wave"],
            *[round(w[k] * 100000) for k in ("external", "spot", "oracle_eth")],
            int(w["depth"]),
            w["closed"],
            round(w["debt"] * 100),
        ]
        for w in waves
    ]


def generate(seeds=100):
    from contextlib import ExitStack

    jobs = [
        (seed, scenario, policy)
        for scenario in SCENARIOS
        for seed in range(seeds)
        for policy in POLICIES
    ]
    out = Path("reports")
    out.mkdir(exist_ok=True)
    writers = {}
    paths = {}
    with ExitStack() as files, ProcessPoolExecutor(
        max_workers=min(8, os.cpu_count() or 1)
    ) as workers:
        for index, group in enumerate(workers.map(matched, jobs)):
            for row, waves, positions in group:
                key = f"{row['seed']}/{row['policy']}/{row['oracle']}/{row['flight']}"
                paths[key] = trajectory(waves)
                # Full endpoint panel, per-LP records and one preselected illustrative trajectory.
                for name, records in (
                    ("runs", [row]),
                    ("waves", waves if row["seed"] == 3 else []),
                    ("positions", positions),
                ):
                    if not records:
                        continue
                    if name not in writers:
                        file = files.enter_context(
                            (out / f"{name}.csv").open("w", newline="")
                        )
                        writers[name] = csv.DictWriter(
                            file, fieldnames=records[0], lineterminator="\n"
                        )
                        writers[name].writeheader()
                    writers[name].writerows(records)
            if (index + 1) % (len(POLICIES) * seeds) == 0:
                scenario = jobs[index][1]
                raw = json.dumps(paths, separators=(",", ":")).encode()
                (out / f"{scenario}.json.gz").write_bytes(
                    gzip.compress(raw, compresslevel=5, mtime=0)
                )
                paths.clear()
            if index % 100 == 0:
                print(index, len(jobs), flush=True)


if __name__ == "__main__":
    generate()
