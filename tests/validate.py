"""Integration checks for regenerated data products."""

from pathlib import Path
from xml.etree import ElementTree
from src.report import OUT, read
from src.simulation import POLICIES, SCENARIOS

runs = read("runs")
waves = read("waves")
assert len(runs) == 96 and len(read("positions")) == 576
for scenario in SCENARIOS:
    for seed in range(12):
        rows = [r for r in runs if r["scenario"] == scenario and r["seed"] == seed]
        assert {r["policy"] for r in rows} == set(POLICIES)
        assert len({r["lvr"] for r in rows}) == 1
        for row in rows:
            path = [
                w
                for w in waves
                if all(w[k] == row[k] for k in ("seed", "policy", "scenario"))
            ]
            assert len([r for r in path if not r["wave"]]) == 60
            assert path[-1]["closed"] == row["closed"]
            assert path[-1]["debt"] == row["debt"]
            if scenario == "Crash":
                assert path[-1]["external"] == 0.6
            if row["policy"] == "Batch":
                assert row["sandwich"] == 0
for name in ("welfare", "spiral"):
    ElementTree.parse(OUT / "figures" / f"{name}.svg")
html = (OUT / "dashboard.html").read_text()
assert "Plotly.react" in html and "__DATA__" not in html
assert all(
    f"{r['scenario']} | {r['policy']}" in Path("PAPER.md").read_text() for r in runs
)
print("Verified 96 runs, 576 LP records, wave endpoints, SVG and HTML outputs")
