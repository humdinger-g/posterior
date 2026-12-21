"""Reproducible entry experiments on the recorded Polymarket pairs."""

import argparse
from collections import Counter
import itertools
from functools import lru_cache
import random
import json
from pathlib import Path
from .assignment import experiment as assign, SCALE
from .entry import setup, menu, allocation, respond, converge
from .procurement import settle
from .discovery import SAMPLE


@lru_cache(maxsize=32)
def frontier(values):
    # For any set of occupied markets, duplicate service increases cost only.
    names = [m for m, v in values]
    return [
        (profile, allocation(values, profile).surplus)
        for profile in itertools.product([None, *names], repeat=4)
        if len(set(profile) - {None}) == sum(bool(x) for x in profile) <= 2
    ]


def experiment(source, n, seed, scale=1, blind=False):
    rng = random.Random(seed)
    books = source["books"]
    values = {name: m["value"] for name, m in books.items()}
    key = tuple(values.items())
    sums = Counter(dict.fromkeys(books, 0))
    totals = Counter()
    for _ in range(n):
        order = rng.sample(range(1, 5), 4)
        rates = [scale * rng.uniform(1, 38) for _ in order]
        plans = [
            dict(p, width=100, strength=[0] * 3, rank=[0, 1, 2]) if blind else p
            for p in source["plans"]
        ]
        menus = [menu(books, p, r) for p, r in zip(plans, rates)]

        def choose(uid, profile):
            return respond(uid, values, menus[uid - 1], profile)

        profile, trace = converge(order, choose)
        if any(choose(i, profile) != profile[i - 1] for i in order):
            raise ValueError("profitable unilateral deviation")
        costs = [
            {None: 0, **{m: t["cost"] for m, t in choices.items()}} for choices in menus
        ]

        def net(p, surplus):
            return surplus - sum(c.get(m, float("inf")) for c, m in zip(costs, p))

        best = max(net(p, v) for p, v in frontier(key))
        assignment = assign(values, menus)
        if abs(assignment.surplus / SCALE - best) > 1e-8:
            raise ValueError("assignment failed independent enumeration")
        awarded = {(i, m) for i, a in assignment.awards.items() for m in a.markets}
        assigned = settle(assignment, awarded, 0)
        sums.update(
            dict(
                assigned_paid=100 - assigned.get(0, 0) / SCALE,
                assigned_full=len(awarded) == 2,
                assigned_served=len(awarded),
                assigned_net=assignment.surplus / SCALE,
            )
        )
        result = allocation(key, tuple(profile))
        actual = net(profile, result.surplus)
        if not blind and scale == 1:
            # At a given cost draw, only the activation sequence changes.
            by_order = {}
            for perm in itertools.permutations(range(1, 5)):
                chosen, _ = converge(perm, choose)
                score = net(chosen, allocation(key, tuple(chosen)).surplus)
                by_order[perm] = score
                totals[perm] += score
            hi, lo = max(by_order.values()), min(by_order.values())
            sums.update(
                dict(
                    best_order=hi,
                    worst_order=lo,
                    mean_order=sum(by_order.values()) / 24,
                    optimal_reachable=abs(hi - best) < 1e-8,
                    order_matters=hi - lo > 1e-8,
                )
            )
        if actual > best + 1e-8:
            raise ValueError("inconsistent optimum")
        delivered = {(i, m) for i, m in enumerate(profile, 1) if m}
        weights = settle(result, delivered, 0)
        failed = min(result.awards, default=None)
        stress = settle(result, {(i, m) for i, m in delivered if i != failed}, 0)
        if stress.get(failed, 0) or any(
            stress.get(i, 0) != weights.get(i, 0) for i in order if i != failed
        ):
            raise ValueError("delivery check failed")
        sums.update(
            dict(
                served=len(delivered),
                empty=not delivered,
                full=len(delivered) == 2,
                paid=100 - weights.get(0, 0),
                withheld=stress.get(0, 0) - weights.get(0, 0),
                moves=len(trace),
                potential=actual,
                optimum=best,
                optimal=abs(actual - best) < 1e-8,
            )
        )
        for i, m in delivered:
            sums["uid" + str(i)] += 1
            sums[m] += 1
            terms = menus[i - 1][m]
            sums["collateral"] += terms["collateral"]
            b = books[m]["b"] / 10000
            sums["yes_depth"] += 100 * sum(
                w * (p + terms["width"]) / 10000
                for w, p in zip([b, 1 - b], terms["mid"])
            )
    if totals:
        sums.update(
            dict(best_fixed=max(totals.values()), worst_fixed=min(totals.values()))
        )
    return {k: round(v / n, 6) for k, v in sorted(sums.items())}


def run(data, n=5000, seed=754):
    if n <= 0:
        raise ValueError("need a positive number of rounds")
    _, source = setup(data)
    return dict(
        digest=source["digest"],
        rounds_per_policy=n,
        seed=seed,
        recorded=experiment(source, n, seed),
        uniform_plan=experiment(source, n, seed, blind=True),
        double_cost=experiment(source, n, seed, scale=2),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--discovery", type=Path, default=SAMPLE)
    cli.add_argument("--rounds", type=int, default=5000)
    args = cli.parse_args()
    print(
        json.dumps(run(json.loads(args.discovery.read_text()), args.rounds), indent=2)
    )
