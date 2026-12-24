from dataclasses import dataclass
from src.amm import D, ZERO


@dataclass
class Loan:
    collateral: dict
    debt: D
    threshold: D = D(".82")
    bonus: D = D(".05")

    def value(self, pools):
        return sum(q * pools[k].price for k, q in self.collateral.items())

    def ltv(self, pools):
        return self.debt / self.value(pools)

    def health(self, pools):
        return self.threshold / self.ltv(pools) if self.debt else D("Infinity")


def unwind(loans, pools, fees):
    """Full close by a backstop. Re-mark surviving accounts after each wave."""
    waves = []
    while True:
        failed = [l for l in loans if l.debt and l.health(pools) < 1]
        if not failed:
            return waves
        sizes = {k: ZERO for k in pools}
        claims = []
        for loan in failed:
            share = min(D(1), loan.debt * (1 + loan.bonus) / loan.value(pools))
            seized = {k: q * share for k, q in loan.collateral.items()}
            claims.append((loan, seized))
            for k, q in seized.items():
                sizes[k] += q
        prices = {}
        for k, q in sizes.items():
            if q:
                prices[k] = pools[k].trade(True, fees[k], amount=q)[1] / q
        for k, q in sizes.items():
            if q:
                pools[k].trade(True, fees[k], amount=q, execute=True)
        loss = ZERO
        for loan, seized in claims:
            cash = sum(prices[k] * q for k, q in seized.items() if q)
            loss += max(ZERO, loan.debt - cash)
            for k, q in seized.items():
                loan.collateral[k] -= q
            loan.debt = ZERO
        waves.append((len(failed), loss, {k: p.price for k, p in pools.items()}))
