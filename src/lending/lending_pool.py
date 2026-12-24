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


class RiskBook:
    """Index accounts by critical normalized price. Closed accounts leave the index."""

    def __init__(self, loans):
        self.healthy_exits = 0
        self.ranked = sorted(
            (
                (l.debt / (l.threshold * sum(l.collateral.values())), l)
                for l in loans
                if l.debt
            ),
            key=lambda pair: pair[0],
            reverse=True,
        )

    def failed(self, marks):
        floor = min(marks.values())
        failed = []
        for critical, loan in self.ranked:
            if critical < floor:
                break
            if loan.debt and loan.threshold * marked(loan, marks) < loan.debt:
                failed.append(loan)
        return failed


def marked(loan, marks):
    return sum(q * marks[k] for k, q in loan.collateral.items())


def unwind(loans, pools, fees, oracle=None, external=None):
    """Full close by a backstop. Re-mark surviving accounts after each wave."""
    book = loans if isinstance(loans, RiskBook) else RiskBook(loans)
    waves = []
    while True:
        marks = oracle or {k: p.price for k, p in pools.items()}
        failed = book.failed(marks)
        if not failed:
            return waves
        sizes = {k: ZERO for k in pools}
        claims = []
        for loan in failed:
            # Only eligibility uses the delayed oracle. Size at live spot in every arm.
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
            if external and marked(loan, external) * loan.threshold >= loan.debt:
                book.healthy_exits += 1
            cash = sum(prices[k] * q for k, q in seized.items() if q)
            loss += max(ZERO, loan.debt - cash)
            for k, q in seized.items():
                loan.collateral[k] -= q
            loan.debt = ZERO
        book.ranked = [pair for pair in book.ranked if pair[1].debt]
        waves.append((len(failed), loss, {k: p.price for k, p in pools.items()}))
