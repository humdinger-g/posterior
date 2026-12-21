"""Reproduce the two-alias grid. Assumes complete service and additive costs."""

from itertools import product
from random import Random
from .procurement import Bid, clear


def run():
    rng = Random(78)
    cases = 0
    for _ in range(100):
        v = {m: rng.randint(1, 6) for m in "ABC"}
        k = rng.randint(1, 3)
        opp = [Bid(j + 2, m, rng.randint(0, 7)) for j in range(2) for m in v]
        costs = {m: rng.randint(0, 7) for m in "AB"}

        def profit(own):
            r = clear(v, opp + own, k, 6 * k)
            return sum(
                a.payment - sum(costs[m] for m in a.markets)
                for u, a in r.awards.items()
                if u in (1, 4)
            )

        honest = profit([Bid(1, m, c) for m, c in costs.items()])
        for asks in product(range(8), repeat=4):
            own = [Bid(u, m, b) for (u, m), b in zip(product((1, 4), "AB"), asks)]
            if profit(own) > honest:
                raise RuntimeError((v, k, opp, costs, own))
            cases += 1
    print(cases, "reports checked against truthful single-UID profit")


if __name__ == "__main__":
    run()
