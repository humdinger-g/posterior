"""Generate figure data and check the coverage law against the auction implementation.

From the project root run python3 -m paper.coverage.
"""

from fractions import Fraction
from math import comb, exp, expm1, log, log1p, sqrt
from pathlib import Path
from random import Random

from subnet.procurement import Bid, clear

ROOT = Path(__file__).parent


def coverage(n, ratio, alpha):
    """F(t)=min(t**alpha,1), ratio=M/v. Solve for the entry probability."""
    assert n >= 2 and ratio > 0 and alpha > 0
    low, high = 0.0, 1.0
    for _ in range(90):
        p = (low + high) / 2
        if log(p) / alpha + log(ratio) < (n - 1) * log1p(-p):
            low = p
        else:
            high = p
    p = (low + high) / 2
    return p, -expm1(n * log1p(-p)), n * p * exp((n - 1) * log1p(-p))


def check_shared_budget():
    """Enumerate equiprobable profiles with two dealers per book and p=1/2."""
    for markets in range(1, 6):
        values = {str(i): 1 for i in range(markets)}
        profiles = 4**markets
        for slots in range(1, markets + 1):
            total = 0
            ways = sum(comb(markets - 1, j) * 3**j for j in range(slots))
            for mask in range(profiles):
                bids = [Bid(i, str(i // 2), 0) for i in range(2 * markets)
                        if mask & (1 << i)]
                result = clear(values, bids, slots, slots)
                opened = len({b.market for b in bids})
                for bid in bids:
                    award = result.awards.get(bid.uid)
                    rival = mask & (1 << (bid.uid ^ 1))
                    assert (award.payment if award else 0) == int(
                        not rival and opened <= slots
                    )
                total += sum(a.payment for a in result.awards.values())
            # Two ways to have exactly one entrant on a given market.
            assert total == 2 * markets * ways

    # Exact comparisons include limits tied for the minimum. Work with
    # unnormalized binomial masses so even very small tails remain exact.
    for markets in [*range(1, 129), 512]:
        for numerator in range(1, 10):
            den = 10
            mass = [comb(markets - 1, j) * numerator**j
                    * (den - numerator)**(markets - 1 - j)
                    for j in range(markets)]
            cdf = 0
            budgets = []
            crossing = None
            for k, frequency in enumerate(mass, 1):
                cdf += frequency
                budgets.append(Fraction(k * den**(markets - 1), cdf))
                if crossing is None and (k == markets or k * mass[k] <= cdf):
                    crossing = k
            optimum = 1 + budgets.index(min(budgets))
            assert crossing == optimum, (markets, numerator, crossing, optimum)
            if numerator == 5 and markets in (8, 32, 128, 512):
                print(markets, optimum, round(float(min(budgets) / markets), 4))


def generate():
    lines = ["K fixed cash thin thick scale payout"]
    for k in range(2, 129):
        cash = coverage(16, k, 1)
        lines.append(
            " ".join(
                map(
                    str,
                    [
                        k,
                        coverage(16, 2, 1)[1],
                        cash[1],
                        coverage(16, k, 2)[1],
                        coverage(16, k, 0.5)[1],
                        coverage(8 * k, k, 1)[1],
                        cash[2],
                    ],
                )
            )
        )
    (ROOT / "coverage.dat").write_text("\n".join(lines) + "\n")
    rng = Random(2606)
    count = 20000
    rows = []
    for k in (2, 8, 32, 128):
        p, exact, pay = coverage(16, k, 1)
        hits = transfers = 0
        for _ in range(count):
            bids = [Bid(i, "m", 0) for i in range(1, 17) if rng.random() < p]
            r = clear({"m": 1}, bids, 1, 1)
            hits += bool(r.awards)
            transfers += sum(a.payment for a in r.awards.values())
        for pred, obs in [(exact, hits / count), (pay, transfers / count)]:
            assert abs(obs - pred) < 5 * sqrt(pred * (1 - pred) / count)
        rows.append(
            f"{k} & {exact:.3f} & {hits / count:.3f} & {pay:.3f} & {transfers / count:.3f} "
            + r"\\"
        )
    (ROOT / "checks.tex").write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    check_shared_budget()
    generate()
