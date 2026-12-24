# MEV & DeFi AMM simulator · v2

[Research paper](PAPER.md) · [Download dashboard](https://raw.githubusercontent.com/nvttlearncode/mev-defi-amm-simulator/main/reports/dashboard.html) · [Bootstrap intervals](reports/summary.csv) · [Paired tests](reports/paired.csv)

A Python laboratory for concentrated liquidity, forced sales and transaction ordering. The v2 experiment pairs 100 seeds across four fee and execution mechanisms, three scenarios, three oracles and two LP withdrawal regimes. Each of the **7,200 simulated market hours** begins with 400 two-asset borrowers.

Under the Extreme shock with fixed LPs and a static fee, five-minute TWAP reduced mean shortfall by 6,882 USD relative to Spot. Enabling endogenous liquidity withdrawal increased shortfall under five-minute TWAP and reduced it under Spot. The paper examines the timing of forced sales behind that difference.

![Oracle lag and liquidity withdrawal](reports/figures/ablation.svg)

## Explore the dashboard

Download the HTML and open in a modern browser with an internet connection for Plotly CDN. Seed 3 is embedded. Other seeds load on demand from the corresponding compressed scenario archive on GitHub when opening the file locally. To use a specific checkout's archives, serve the directory with `python -m http.server 8000 --directory reports` and open `/dashboard.html` on that server.

Select Jump, Crash (−40%) or Extreme (−60% with thin liquidity), Spot or TWAP, and fixed or endogenous LPs. The comparison chart shows all mechanisms with pointwise 95% intervals. Select a mechanism and seed for individual wave and depth charts. Vertical price moves correspond to successive liquidation rounds at a single timestamp.

## Reproduce

From the repository root with Python 3.11:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
OPENBLAS_NUM_THREADS=1 python -m src.report
python -m tests.validate
```

The report command runs the full experiment and regenerates CSVs, compressed trajectories, SVGs, the paper tables and the CDN-backed Plotly page. To rebuild the statistical outputs and charts from existing trajectories and endpoints, run `OPENBLAS_NUM_THREADS=1 python -c "from src.report import render; render()"`. In Docker the generated paper stays inside the container unless copied out.

```sh
docker build -t mev-lab .
docker run --rm mev-lab python -m pytest -q
docker run --rm -v "$PWD/reports:/lab/reports" mev-lab
```

## Research API

Use integers and Decimal strings for economic inputs. Set Decimal precision to 72 in new worker threads. Token X is the risky asset and Y is cash. Each market has a positive root price and unique position IDs.

```python
from src.amm import Pool, D
from src.mev import best_cycle

a, b = Pool(D("1.02")), Pool()
for book in (a,b):
    book.mint("wide", -5000, 5000, 100000)
    book.mint("tight", -250, 250, 50000)
markets = [("X", "USD", book, D(".003")) for book in (a,b)]
profit, size, route = best_cycle(markets, "USD", D(5000))
print(profit, size)
```

- [AMM](src/amm) quotes by default. Pass execute=True to commit. Burns collect all pending fees. Exhausting contiguous depth raises DepthError atomically for one swap.
- [MEV](src/mev) sizes the best simple cycle and solves a single victim counterfactual. [Mechanisms](src/mechanisms) includes external alignment and two-sided uniform batch clearing.
- [Lending](src/lending) settles a full wave through shared pools. [Simulation](src/simulation.py) defines bands, stochastic paths, timing and portfolio draws.
- [Runs](reports/runs.csv) contains one observation per seed and treatment. [Waves](reports/waves.csv) records pre-sale marks and every repricing round for seed 3 across all cells. [Positions](reports/positions.csv) records per-LP fees, discrete LVR and the diffusion benchmark.

- [Inference](src/inference.py) uses 5,000 bootstrap resamples and 9,999 sign flips. Paired CSV labels use oracle/flight/policy, where 1 enables the flight rule. Effects are treatment minus baseline.
- The three compressed scenario archives contain all seeds, keyed by seed/policy/oracle/flight. Each observation holds minute, wave, external ETH price, ETH spot, ETH oracle, wide-band liquidity, cumulative closures and shortfall. Divide prices by 100,000 and shortfall by 100 for display.

All monetary values use normalized synthetic USD units. Use the reported comparisons within this model's fixed demand and oracle assumptions.
