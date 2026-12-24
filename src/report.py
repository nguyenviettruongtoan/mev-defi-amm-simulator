"""Rebuild the complete experiment, figures and embedded paper table."""

import csv
import json
from pathlib import Path
from statistics import mean
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from plotly.offline import get_plotlyjs
from src.simulation import POLICIES, SCENARIOS, BANDS, generate

OUT = Path("reports")
METRICS = {
    "net_bp": "LP excess (bp)",
    "nav_pct": "LP NAV (%)",
    "slip_bp": "Execution cost (bp)",
    "mev": "MEV (USD)",
    "sandwich": "Sandwich (USD)",
    "closed": "Closures",
    "debt": "Shortfall (USD)",
}
COLORS = ["#2353ac", "#00846b", "#c35722", "#8454bb"]


def read(name):
    with (OUT / f"{name}.csv").open() as file:
        return [
            {k: v if k in ("scenario", "policy", "lp") else float(v) for k, v in row.items()}
            for row in csv.DictReader(file)
        ]


def render():
    runs, waves = read("runs"), read("waves")
    summary = []
    for scenario in SCENARIOS:
        for policy in POLICIES:
            rows = [
                r for r in runs if r["scenario"] == scenario and r["policy"] == policy
            ]
            summary.append(
                dict(
                    scenario=scenario,
                    policy=policy,
                    **{key: mean(r[key] for r in rows) for key in METRICS},
                )
            )
    table = [
        "| Scenario | Policy | " + " | ".join(METRICS.values()) + " |",
        "|" + "---|" * (2 + len(METRICS)),
    ]
    for row in summary:
        table.append(
            f"| {row['scenario']} | {row['policy']} | "
            + " | ".join(f"{row[k]:,.2f}" for k in METRICS)
            + " |"
        )
    paper = Path("PAPER.md")
    marker = "<!-- simulation -->"
    before, _, after = paper.read_text().split(marker)
    paper.write_text(marker.join([before, "\n\n" + "\n".join(table) + "\n\n", after]))
    figures = OUT / "figures"
    figures.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 3, figsize=(14, 7), layout="constrained")
    for ax, key in zip(
        axes.flat, ["net_bp", "slip_bp", "mev", "sandwich", "closed", "nav_pct"]
    ):
        for i, policy in enumerate(POLICIES):
            values = [r[key] for r in summary if r["policy"] == policy]
            ax.bar(
                [j + i * 0.2 - 0.3 for j in (0, 1)],
                values,
                width=0.18,
                color=COLORS[i],
                label=policy,
            )
        ax.set_xticks([0, 1], SCENARIOS)
        ax.set_title(METRICS[key])
        ax.axhline(0, color="#425268", lw=0.6)
    axes[0, 0].legend(fontsize=8)
    fig.savefig(figures / "welfare.svg")
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), layout="constrained")
    group = [w for w in waves if w["scenario"] == "Crash" and w["seed"] == 3]
    for policy, color in zip(POLICIES, COLORS):
        rows = [w for w in group if w["policy"] == policy]
        axes[0].plot(
            [r["minute"] for r in rows],
            [r["closed"] for r in rows],
            label=policy,
            color=color,
        )
        rows = [r for r in rows if r["minute"] == 37]
        axes[1].plot(
            [r["wave"] for r in rows], [r["spot"] for r in rows], "o-", color=color
        )
    axes[0].legend()
    axes[0].set(xlabel="Minute", ylabel="Cumulative closed accounts")
    axes[1].set(xlabel="Wave at minute 37", ylabel="ETH spot (USD)")
    fig.suptitle("Crash · seed 3")
    fig.savefig(figures / "spiral.svg")
    plt.close(fig)
    data = dict(
        summary=summary, waves=waves, bands=BANDS, metrics=METRICS, colors=COLORS
    )
    html = (
        Path("src/dashboard.html")
        .read_text()
        .replace("__PLOTLY__", get_plotlyjs())
        .replace("__DATA__", json.dumps(data))
    )
    (OUT / "dashboard.html").write_text(html)


if __name__ == "__main__":
    generate()
    render()
