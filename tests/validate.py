"""Check regenerated panels and presentation artifacts, including every archived path."""

import gzip
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree

from src.inference import OUT, CELLS, N, METRICS, cell, read
from src.simulation import SCENARIOS

runs = read("runs")
panel = {(cell(row), int(row["seed"])): row for row in runs}
assert len(runs) == len(panel) == 7200
assert set(panel) == {(c, s) for c in CELLS for s in range(N)}
positions = Counter((cell(r), int(r["seed"])) for r in read("positions"))
assert positions == Counter({k: 6 for k in panel})
assert set(map(cell, read("waves"))) == set(CELLS)
for scenario in SCENARIOS:
    paths = json.loads(gzip.decompress((OUT / f"{scenario}.json.gz").read_bytes()))
    assert len(paths) == 2400
    for key, rows in paths.items():
        seed, policy, oracle, flight = key.split("/")
        row = panel[(scenario, oracle, int(flight), policy), int(seed)]
        assert [r[0] for r in rows if not r[1]] == list(range(1, 61))
        assert int(row["closed"]) == rows[-1][6] <= 400
        assert abs(float(row["debt"]) - rows[-1][7] / 100) <= 0.005001
        assert all(a[6] <= b[6] and a[7] <= b[7] for a, b in zip(rows, rows[1:]))
        if scenario != "Jump":
            assert rows[-1][2] == (40000 if scenario == "Extreme" else 60000)
        if policy == "Batch":
            assert float(row["sandwich"]) == 0
        if oracle != "Spot":
            assert int(row["secondary"]) == 0
        if flight == "0":
            assert not int(row["exited"])
        assert int(row["healthy"]) <= int(row["closed"])

summary = read("summary")
assert len(summary) == len(CELLS) * len(METRICS)
for row in summary:
    metric = row["metric"]
    values = [float(panel[cell(row), s][metric]) for s in range(N)]
    assert math.isclose(mean(values), float(row["mean"]), abs_tol=1e-9)
    assert float(row["low"]) <= float(row["high"])
    if metric == "debt" and row["scenario"] == "Extreme":
        assert mean(values) > 0
tests = read("paired")
assert len(tests) == 216 * len(METRICS)
assert all(0 < float(row["p"]) <= float(row["p_holm"]) <= 1 for row in tests)
for name in ("welfare", "spiral", "ablation"):
    ElementTree.parse(OUT / "figures" / f"{name}.svg")
html = (OUT / "dashboard.html").read_text()
assert len(html.encode()) < 300000
assert "cdn.plot.ly" in html and "Plotly.react" in html
assert all(tag not in html for tag in ("__DATA__", "__PLOT__", "__PREVIEW__"))
assert "Holm p" in Path("PAPER.md").read_text()
print("Validated 7,200 markets, 43,200 LP records and all 100 seeds per cell.")
