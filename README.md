# MEV & DeFi AMM simulator

A reproducible, offline Python laboratory for concentrated liquidity, forced sales and transaction ordering. The bundled experiment runs **96 one-hour markets** with 400 cross-collateral borrowers per market.

Download and open [the interactive dashboard](reports/dashboard.html) locally. Choose Crash, seed 3, Static and inspect minute 37. The repeated timestamps show successive liquidation rounds before external arbitrage resumes. See [the paper](PAPER.md) for assumptions and interpretation.

![Mechanism outcomes](reports/figures/welfare.svg)

## Reproduce

From the repository root with Python 3.11:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
python -m src.report
python -m tests.validate
```

The report command replaces the experiment CSVs, SVGs, embedded results table and self-contained Plotly page. The offline HTML includes the Plotly JavaScript distribution. In Docker the generated paper stays inside the container unless copied out.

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
- [Runs](reports/runs.csv) contains one observation per policy and path. [Waves](reports/waves.csv) records pre-sale marks and every repricing round. [Positions](reports/positions.csv) records per-LP fees, discrete LVR and the diffusion benchmark.

All monetary values use normalized synthetic USD units. Use the reported comparisons within this model's fixed demand and oracle assumptions.
