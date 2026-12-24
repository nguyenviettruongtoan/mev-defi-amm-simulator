"""Paired, path-level inference for balanced factorial simulations."""

import csv
from itertools import combinations, product
from pathlib import Path

import numpy as np

from src.experiment import ORACLES
from src.simulation import POLICIES, SCENARIOS

OUT = Path("reports")
METRICS = {
    "net_bp": "LP excess (bp)",
    "nav_pct": "LP NAV (%)",
    "slip_bp": "Execution cost (bp)",
    "mev": "MEV (USD)",
    "sandwich": "Sandwich (USD)",
    "closed": "Closures",
    "debt": "Shortfall (USD)",
    "secondary": "Secondary closures",
    "healthy": "Externally healthy closures",
    "exited": "LP flight probability",
    "default": "Shortfall probability",
    "max_waves": "Peak rounds",
}
CELLS = list(product(SCENARIOS, ORACLES, (0, 1), POLICIES))
N = 100
B = 5000
R = 9999


def read(name):
    with (OUT / f"{name}.csv").open() as file:
        return list(csv.DictReader(file))


def write(name, rows):
    with (OUT / f"{name}.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def cell(r):
    return r["scenario"], r["oracle"], int(r["flight"]), r["policy"]


def holm(p):
    order = p.argsort(axis=0)
    ranked = np.take_along_axis(p, order, axis=0)
    adjusted = np.maximum.accumulate(ranked * np.arange(len(p), 0, -1)[:, None], axis=0)
    return np.take_along_axis(adjusted.clip(max=1), order.argsort(axis=0), axis=0)


def contrasts():
    for scenario, oracle, flight in product(SCENARIOS, ORACLES, (0, 1)):
        yield "policy", [
            ((scenario, oracle, flight, a), (scenario, oracle, flight, b))
            for a, b in combinations(POLICIES, 2)
        ]
    for scenario, policy, flight in product(SCENARIOS, POLICIES, (0, 1)):
        yield "oracle", [
            ((scenario, a, flight, policy), (scenario, b, flight, policy))
            for a, b in combinations(ORACLES, 2)
        ]
    for scenario, oracle in product(SCENARIOS, ORACLES):
        yield "flight", [
            ((scenario, oracle, 0, p), (scenario, oracle, 1, p)) for p in POLICIES
        ]


def infer():
    panel = {c: {} for c in CELLS}
    for row in read("runs"):
        block = panel[cell(row)]
        seed = int(row["seed"])
        if seed in block:
            raise ValueError("duplicate seed")
        block[seed] = [float(row[k]) for k in METRICS]
    values = {c: np.array([group[i] for i in range(N)]) for c, group in panel.items()}
    rng = np.random.default_rng(20261225)
    weights = rng.multinomial(N, np.full(N, 1 / N), B) / N
    signs = rng.choice([-1.0, 1.0], size=(R, N))

    def estimate(data):
        draws = weights @ data
        low, high = np.quantile(draws, [0.025, 0.975], axis=0)
        return np.stack([data.mean(axis=0), low, high], axis=1)

    summary = []
    estimates = {}
    for c, data in values.items():
        scenario, oracle, flight, policy = c
        estimates[c] = {}
        for metric, (avg, low, high) in zip(METRICS, estimate(data)):
            estimates[c][metric] = (avg, low, high)
            summary.append(
                dict(
                    scenario=scenario,
                    oracle=oracle,
                    flight=flight,
                    policy=policy,
                    metric=metric,
                    n=N,
                    mean=avg,
                    low=low,
                    high=high,
                )
            )
    write("summary", summary)
    tests = []
    for family, pairs in contrasts():
        rows = []
        probabilities = []
        for baseline, treatment in pairs:
            delta = values[treatment] - values[baseline]
            observed = abs(delta.sum(axis=0))
            simulated = abs(signs @ delta)
            extreme = simulated >= observed * (1 - 1e-12)
            p = (1 + extreme.sum(axis=0)) / (R + 1)
            probabilities.append(p)
            for metric, (avg, low, high), raw in zip(METRICS, estimate(delta), p):
                rows.append(
                    dict(
                        family=family,
                        scenario=baseline[0],
                        baseline="/".join(map(str, baseline[1:])),
                        treatment="/".join(map(str, treatment[1:])),
                        metric=metric,
                        n=N,
                        delta=avg,
                        low=low,
                        high=high,
                        p=raw,
                    )
                )
        for row, adj in zip(rows, holm(np.array(probabilities)).ravel()):
            tests.append(dict(**row, p_holm=adj))
    write("paired", tests)
    return estimates, tests
