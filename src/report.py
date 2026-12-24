"""Rebuild the balanced panel, statistical comparisons, paper and dashboard."""

import base64
import gzip
import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from plotly.io import to_html

from src.experiment import ORACLES
from src.inference import METRICS, OUT, cell, infer, read
from src.simulation import BANDS, POLICIES, SCENARIOS, generate

COLORS = ["#2353ac", "#00846b", "#c35722", "#8454bb"]
FIGURES = OUT / "figures"


def save(fig, name):
    fig.savefig(FIGURES / f"{name}.svg", metadata={"Date": None})
    plt.close(fig)


def panels(summary):
    plt.rcParams.update(
        {
            "svg.hashsalt": "liquidity-v2",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
        }
    )
    FIGURES.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 3, figsize=(14, 7), layout="constrained")
    for ax, key in zip(
        axes.flat, ["net_bp", "slip_bp", "mev", "debt", "secondary", "healthy"]
    ):
        for i, policy in enumerate(POLICIES):
            for j, scenario in enumerate(SCENARIOS):
                avg, lo, hi = summary[scenario, "Spot", 0, policy][key]
                ax.errorbar(
                    j + (i - 1.5) * 0.15,
                    avg,
                    yerr=[[avg - lo], [hi - avg]],
                    fmt="o",
                    capsize=3,
                    color=COLORS[i],
                    label=policy if j == 0 else None,
                )
        ax.set_xticks(range(3), SCENARIOS)
        ax.set_title(METRICS[key])
        ax.axhline(0, color="#425268", lw=0.6)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Spot oracle · fixed liquidity · means and 95% bootstrap intervals")
    save(fig, "welfare")
    fig, axes = plt.subplots(2, 3, figsize=(14, 7), layout="constrained")
    for ax, (scenario, key) in zip(
        axes.flat,
        [(s, k) for s in SCENARIOS[1:] for k in ("debt", "secondary", "healthy")],
    ):
        for i, policy in enumerate(POLICIES):
            for j, oracle in enumerate(ORACLES):
                values = [summary[scenario, oracle, f, policy][key][0] for f in (0, 1)]
                x = j + (i - 1.5) * 0.17
                ax.plot([x - 0.04, x + 0.04], values, color=COLORS[i], lw=1.5)
                ax.scatter(
                    x - 0.04,
                    values[0],
                    edgecolors=COLORS[i],
                    facecolors="white",
                    label=policy if j == 0 else None,
                )
                ax.scatter(x + 0.04, values[1], color=COLORS[i])
        ax.set_xticks(range(3), ORACLES)
        ax.set_title(f"{scenario} · {METRICS[key]}", fontsize=11)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle(
        "Oracle lag and liquidity withdrawal · open = fixed LPs, filled = flight enabled"
    )
    save(fig, "ablation")
    waves = read("waves")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4), layout="constrained")
    for oracle, color in zip(ORACLES, COLORS):
        rows = [w for w in waves if cell(w) == ("Extreme", oracle, 1, "Static")]
        for ax, key in zip(axes, ["spot", "closed", "debt"]):
            ax.plot(
                [int(r["minute"]) for r in rows],
                [float(r[key]) for r in rows],
                label=oracle,
                color=color,
            )
    for ax, title in zip(
        axes, ["ETH spot (USD)", "Cumulative closures", "Realized shortfall (USD)"]
    ):
        ax.set(xlabel="Minute", title=title)
    axes[0].legend()
    fig.suptitle("Extreme · Static · LP flight enabled · seed 3")
    save(fig, "spiral")


def dashboard(summary):
    def key(c):
        return "/".join(map(str, c))

    preview = {}
    for scenario in SCENARIOS:
        paths = json.loads(gzip.decompress((OUT / f"{scenario}.json.gz").read_bytes()))
        preview.update(
            {scenario + "/" + k: v for k, v in paths.items() if k.startswith("3/")}
        )
    packed = gzip.compress(json.dumps(preview, separators=(",", ":")).encode(), mtime=0)
    exits = {key(c): ["0"] * 100 for c in summary}
    for r in read("runs"):
        exits[key(cell(r))][int(r["seed"])] = r["exited"]
    data = dict(
        metrics=METRICS,
        colors=COLORS,
        bands=BANDS,
        policies=POLICIES,
        exits={k: "".join(v) for k, v in exits.items()},
        summary={
            key(c): {
                metric: [round(x, 7) for x in triple]
                for metric, triple in stats.items()
            }
            for c, stats in summary.items()
        },
    )
    plot = to_html(
        {"data": [], "layout": {"template": None}},
        include_plotlyjs="cdn",
        full_html=False,
        div_id="compare",
        default_height="310px",
        config={"displaylogo": False},
    )
    page = (
        Path("src/dashboard.html")
        .read_text()
        .replace("__PLOT__", plot)
        .replace("__DATA__", json.dumps(data, separators=(",", ":")))
        .replace("__PREVIEW__", base64.b64encode(packed).decode())
    )
    if len(page.encode()) >= 300000:
        raise ValueError("dashboard exceeds byte budget")
    (OUT / "dashboard.html").write_text(page)


def paper(summary, tests):
    def fmt(triple):
        avg, low, high = triple
        return f"{avg:,.2f} [{low:,.2f}, {high:,.2f}]"

    lines = []

    def table(header, rows):
        lines.extend(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)])
        lines.extend("| " + " | ".join(row) + " |" for row in rows)
        lines.append("")

    lines.extend(["### Fixed LPs and spot eligibility", ""])
    keys = ["net_bp", "slip_bp", "mev", "debt"]
    table(
        ["Scenario", "Policy"] + [METRICS[k] for k in keys],
        [
            [s, p] + [fmt(summary[s, "Spot", 0, p][k]) for k in keys]
            for s in SCENARIOS
            for p in POLICIES
        ],
    )
    lines.extend(["### Oracle and flight ablations · Static fee", ""])
    table(
        [
            "Scenario",
            "Oracle",
            "LP rule",
            "Shortfall (USD)",
            "Secondary closures",
            "Externally healthy closures",
            "Exit probability",
        ],
        [
            [s, o, ("Flight" if f else "Fixed")]
            + [
                fmt(summary[s, o, f, "Static"][k])
                for k in ("debt", "secondary", "healthy", "exited")
            ]
            for s in SCENARIOS[1:]
            for o in ORACLES
            for f in (0, 1)
        ],
    )
    lines.extend(["### Matched policy contrasts · Extreme, spot, fixed LPs", ""])
    table(
        ["Treatment minus baseline", "Endpoint", "Mean difference [95% CI]", "Holm p"],
        [
            [
                r["treatment"].split("/")[-1] + " − " + r["baseline"].split("/")[-1],
                METRICS[r["metric"]],
                fmt((r["delta"], r["low"], r["high"])),
                f"{r['p_holm']:.4f}",
            ]
            for r in tests
            if r["family"] == "policy"
            and r["scenario"] == "Extreme"
            and r["baseline"].startswith("Spot/0/")
            and r["metric"] in ("debt", "mev")
        ],
    )
    lines.extend(["### Paired effect of enabling LP flight · Extreme", ""])
    table(
        ["Oracle", "Policy", "Shortfall change (USD) [95% CI]", "Holm p"],
        [
            [
                r["baseline"].split("/")[0],
                r["baseline"].split("/")[-1],
                fmt((r["delta"], r["low"], r["high"])),
                f"{r['p_holm']:.4f}",
            ]
            for r in tests
            if r["family"] == "flight"
            and r["scenario"] == "Extreme"
            and r["metric"] == "debt"
        ],
    )
    path = Path("PAPER.md")
    marker = "<!-- simulation -->"
    before, _, after = path.read_text().split(marker)
    path.write_text(marker.join([before, "\n\n" + "\n".join(lines) + "\n", after]))


def render():
    summary, tests = infer()
    panels(summary)
    dashboard(summary)
    paper(summary, tests)


if __name__ == "__main__":
    generate()
    render()
