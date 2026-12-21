"""Reproduce the local economic exhibits. Values and asks are synthetic integers."""

from itertools import product
from random import Random
from time import perf_counter
import json
from .procurement import Bid, clear


def earned(result, uid):
    return result.awards[uid].payment if uid in result.awards else 0


def fee_caps(net_fees, unit_ceiling, slots, budget):
    """Experimental renewal only. All amounts expressed in the same integer minor unit."""
    if any(type(n) is not int or n <= 0 for n in (unit_ceiling, slots, budget)):
        raise ValueError("positive integers required")
    if any(type(f) is not int or f < 0 for f in net_fees.values()):
        raise ValueError("invalid fee")
    return {
        m: min(budget // slots, f // (2 * unit_ceiling)) for m, f in net_fees.items()
    }


def suppliers(rounds=2000):
    rng = Random(27)
    values = {str(i): 50 for i in range(6)}
    totals = {n: dict(surplus=0, payment=0, awards=0) for n in [1, 2, 4, 8]}
    for _ in range(rounds):
        bids = [Bid(uid, m, rng.randint(10, 65)) for uid in range(1, 9) for m in values]
        for n, t in totals.items():
            r = clear(values, [b for b in bids if b.uid <= n], 2, 100)
            t["surplus"] += r.surplus
            t["payment"] += sum(a.payment for a in r.awards.values())
            t["awards"] += sum(len(a.markets) for a in r.awards.values())
    return {
        n: {k: round(v / rounds, 4) for k, v in t.items()} for n, t in totals.items()
    }


def coalition(backup=None):
    # Coalition controls two bidders in market A. The competitor in B is independent.
    v = dict(A=50, B=40, C=30)

    def run(x, y):
        bids = [Bid(1, "A", x), Bid(2, "A", y), Bid(3, "B", 14), Bid(4, "C", 10)]
        if backup is not None:
            bids.append(Bid(5, "A", backup))
        r = clear(v, bids, 2, 100)
        return sum(earned(r, i) - c for i, c in [(1, 12), (2, 20)] if i in r.awards)

    honest = run(12, 20)
    outcomes = [(run(x, y), x, y) for x, y in product(range(51), repeat=2)]
    best = max(t[0] for t in outcomes)
    return dict(
        honest=honest,
        best=best,
        profitable=sum(p > honest for p, _, _ in outcomes),
        cases=len(outcomes),
        example=next([x, y] for p, x, y in outcomes if p == best and x == 12),
    )


def scale():
    bids = [
        Bid(i, str(m), 10 + (i * 17 + m * 13) % 60)
        for i in range(1, 101)
        for m in range(1000)
    ]
    values = {str(m): 100 for m in range(1000)}
    times = []
    for _ in range(5):
        start = perf_counter()
        r = clear(values, bids, 20, 2000)
        times.append(round(1000 * (perf_counter() - start), 2))
    return dict(
        bids=len(bids),
        markets=len(values),
        slots=20,
        winning_uids=len(r.awards),
        milliseconds=times,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                suppliers=suppliers(),
                coalition=coalition(),
                backup={b: coalition(b) for b in (20, 22, 25, 30)},
                scale=scale(),
            ),
            indent=2,
        )
    )
