"""One fixed-budget procurement round. All amounts are integer weight units."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Mapping


def integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"expected integer >= {minimum}, got {value!r}")


@dataclass(frozen=True)
class Bid:
    uid: int
    market: str
    ask: int


@dataclass(frozen=True)
class Award:
    markets: tuple[str, ...]
    ask: int
    alternative: int
    payment: int


@dataclass(frozen=True)
class Result:
    budget: int
    surplus: int
    awards: dict[int, Award]


def clear(
    values: Mapping[str, int], bids: Iterable[Bid], slots: int, budget: int
) -> Result:
    """Inputs must already have passed identity, funding and deadline checks."""
    integer(budget, 1)
    integer(slots, 1)
    for market, value in values.items():
        integer(value)
        if not isinstance(market, str) or not market or value > budget // slots:
            raise ValueError(f"invalid market or reserve: {market!r}")

    # Only two distinct bidders per market can matter under single-UID removal.
    cheapest = defaultdict(dict)
    for bid in bids:
        integer(bid.uid)
        integer(bid.ask)
        if bid.market not in values or bid.ask >= values[bid.market]:
            continue
        prices = cheapest[bid.market]
        prices[bid.uid] = min(prices.get(bid.uid, bid.ask), bid.ask)

    candidates = []
    for market, prices in cheapest.items():
        for ask, uid in sorted((p, u) for u, p in prices.items())[:2]:
            candidates.append((ask - values[market], market, uid, ask))
    candidates.sort()

    def solve(excluded=None):
        chosen = {}
        for neg_gain, market, uid, ask in candidates:
            if uid != excluded and market not in chosen:
                chosen[market] = (uid, ask, -neg_gain)
                if len(chosen) == slots:
                    break
        return chosen, sum(row[2] for row in chosen.values())

    winners, surplus = solve()
    by_uid = defaultdict(list)
    for market, (uid, _, _) in winners.items():
        by_uid[uid].append(market)
    awards = {}
    for uid, markets in by_uid.items():
        _, alternative = solve(uid)
        ask = sum(winners[m][1] for m in markets)
        awards[uid] = Award(
            tuple(markets), ask, alternative, ask + surplus - alternative
        )
    return Result(budget, surplus, awards)


def settle(
    result: Result, delivered: set[tuple[int, str]], burn_uid: int
) -> dict[int, int]:
    """Target weights before Yuma. Delivery evidence belongs to this round only."""
    integer(burn_uid)
    if burn_uid in result.awards:
        raise ValueError("burn UID cannot be a winner")
    weights = {
        uid: a.payment
        for uid, a in result.awards.items()
        if a.payment and all((uid, m) in delivered for m in a.markets)
    }
    rest = result.budget - sum(weights.values())
    if rest < 0:
        raise ValueError("payments exceed the round budget")
    if rest:
        weights[burn_uid] = rest
    return weights
