"""Continuous sandwich sizing across initialized ticks using rational pieces."""

from decimal import getcontext

from dataclasses import dataclass
from src.amm import D, ZERO, ONE


# Coefficients in ascending powers of gross front size.
def combine(a, b, scale=ONE):
    result = list(a) + [ZERO] * max(0, len(b) - len(a))
    for i, c in enumerate(b):
        result[i] += scale * c
    return result


def multiply(a, b):
    result = [ZERO] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i + j] += x * y
    return result


def derivative(a):
    return [i * x for i, x in enumerate(a) if i]


def evaluate(a, x):
    value = ZERO
    for c in reversed(a):
        value = value * x + c
    return value


def roots(poly, left, right):
    """Partition at derivative zeros. Include critical points for repeated roots."""
    while poly and not poly[-1]:
        poly = poly[:-1]
    if len(poly) < 2:
        return []
    if len(poly) == 2:
        x = -poly[0] / poly[1]
        return [x] if left < x < right else []
    critical = roots(derivative(poly), left, right)
    result = list(critical)
    for lo, hi in zip([left] + critical, critical + [right]):
        sign = evaluate(poly, lo) > 0
        if sign == (evaluate(poly, hi) > 0):
            continue
        for _ in range(min(195, getcontext().prec * 3)):
            mid = (lo + hi) / 2
            if (evaluate(poly, mid) > 0) == sign:
                lo = mid
            else:
                hi = mid
        result.append((lo + hi) / 2)
    return sorted(result)


@dataclass
class Band:
    start: D
    output: D
    reserve: D
    k: D

    def fraction(self, g, offset):
        # F(g*z+offset) = output + k/reserve - k/(reserve+g*z+offset-start)
        den = [self.reserve + offset - self.start, g]
        return combine([-self.k], den, self.output + self.k / self.reserve), den


def candidates_across(pool, sell, fee, h, victim, budget, minimum, edges):
    g = 1 - fee
    v = g * victim
    bands = []
    cuts = {ZERO}
    s = pool.s
    spent = out = ZERO
    for edge in sorted(set(edges), reverse=sell):
        depth = sum(
            p.liquidity
            for p in pool.positions.values()
            if (p.a < s <= p.b if sell else p.a <= s < p.b)
        )
        if not depth:
            break
        bands.append(Band(spent, out, depth / s if sell else depth * s, depth**2))
        spent += depth * (1 / edge - 1 / s if sell else edge - s)
        out += depth * (s - edge if sell else 1 / s - 1 / edge)
        s = edge
        cuts.update([spent / g, (spent - v) / g])
        if spent >= g * budget + v:
            break
    cap = min(budget, (spent - v) / g)
    if cap <= 0:
        return
    cuts.add(cap)
    ordered = sorted(z for z in cuts if ZERO <= z <= cap)

    def band(q):
        return next(b for b in reversed(bands) if b.start <= q)

    for left, right in zip(ordered, ordered[1:]):
        mid = g * (left + right) / 2
        front, fd = band(mid).fraction(g, ZERO)
        total, td = band(mid + v).fraction(g, v)
        den = multiply(fd, td)
        end = multiply(total, fd)
        inventory = multiply(front, td)
        fill_limit = combine(combine(end, inventory, -ONE), den, -minimum)
        yield left
        yield right
        yield from roots(fill_limit, left, right)
        residual = combine(end, inventory, -h)
        for b in bands:
            # Remaining net coordinate = start-reserve + K * den / divisor.
            divisor = combine([-x for x in residual], den, b.output + b.k / b.reserve)
            yield from roots(combine(residual, den, -b.output), left, right)
            num = combine(
                multiply(derivative(den), divisor),
                multiply(den, derivative(divisor)),
                -ONE,
            )
            stationary = combine(
                [-fee * x for x in multiply(divisor, divisor)], num, -b.k
            )
            yield from roots(stationary, left, right)
