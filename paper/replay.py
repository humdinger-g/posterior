"""Reproduce the paper's implementation results from the signed local round."""

import json
from copy import deepcopy
from itertools import product
from pathlib import Path

from subnet.audit import verify
from subnet.procurement import Bid, clear, settle
from subnet.validator import validate

ROOT = Path(__file__).resolve().parents[1]


def replacement(values, bids, result):
    """Price a winning portfolio from the best unused surplus on each market."""
    prices = {}
    for uid, award in result.awards.items():
        retained = {m for i, a in result.awards.items() if i != uid for m in a.markets}
        available = {m: 0 for m in values if m not in retained}
        for b in bids:
            if b.uid != uid and b.market in available:
                available[b.market] = max(available[b.market], values[b.market] - b.ask)
        substitutes = sorted(available.values(), reverse=True)[:len(award.markets)]
        prices[uid] = sum(values[m] for m in award.markets) - sum(substitutes)
    return prices


def portfolios():
    # Two dealers, three markets. Each dealer can omit a market, offer
    # zero, request one unit or bid exactly two. Include ties and reserves.
    values = {"A": 3, "B": 2, "C": 1}
    pairs = list(product([1, 2], values))
    cases = 0
    for requests in product([None, 0, 1, 2], repeat=len(pairs)):
        bids = [Bid(i, m, d) for (i, m), d in zip(pairs, requests) if d is not None]
        for k in (1, 2, 3):
            result = clear(values, bids, k, 9)
            assert replacement(values, bids, result) == {
                i: a.payment for i, a in result.awards.items()
            }
            cases += 1
    print("portfolio comparisons", cases)


def replay():
    data = json.loads((ROOT / "demo/round.json").read_text())
    report = verify(data)
    manifest = data["manifest"]
    values = {m: v["value"] for m, v in manifest["markets"].items()}
    assert (manifest["budget"], manifest["slots"], manifest["burn_uid"]) == (100, 2, 0)
    assert values == {"1-2": 50, "1-3": 40, "5-6": 30}
    bids = []
    posts = {q["tx"]: q for q in data["evidence"]}
    assert len(posts) == 8
    for signed in data["offers"]:
        d = signed["data"]
        bids.append(Bid(d["uid"], d["market"], d["ask"]))
        for tx in d["txs"]:
            q = posts[tx]
            bid, ask = q["bid"], q["ask"]
            assert q["lots"] == 10_000
            escrow = q["lots"] * (10_000 - ask + bid)
            spent = q["used"][0] * (10_000 - ask) + q["used"][1] * bid
            unused = q["left"][0] * (10_000 - ask) + q["left"][1] * bid
            assert escrow == spent + unused
            if q["id"] == 1:
                assert (escrow, spent, unused) == (98_000_000, 3_400_000, 94_600_000)
    assert [b.ask for b in bids] == [12, 20, 14, 10]
    result = clear(values, bids, 2, 100)
    assert result.surplus == 64
    assert {i: a.alternative for i, a in result.awards.items()} == {1: 56, 3: 58}
    assert replacement(values, bids, result) == {1: 20, 3: 20}
    assert report["weights"] == {0: 60, 1: 20, 3: 20}
    assert report["u16"] == {0: 65535, 1: 21845, 3: 21845}
    # Counterfactuals are separate computations, never modified signed bids.
    damaged = deepcopy(data["evidence"])
    next(q for q in damaged if q["id"] == 1)["left"][0] -= 1
    failed = validate(manifest, data["offers"], data["posted"], damaged)
    assert failed["weights"] == {0: 80, 3: 20}
    deviation = [Bid(b.uid, b.market, 0) if b.uid == 2 else b for b in bids]
    assert clear(values, deviation, 2, 100).awards[2].payment == 12
    zero = clear(values, [Bid(b.uid, b.market, 0) for b in bids], 2, 100)
    delivered = {tuple(x) for x in report["delivered"]}
    assert settle(zero, delivered, 0) == {0: 90, 3: 10}
    print("recorded", report["weights"], "failed delivery", failed["weights"],
          "zero requests", settle(zero, delivered, 0))


if __name__ == "__main__":
    replay()
    portfolios()
