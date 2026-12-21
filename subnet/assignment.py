"""Capacity-one procurement before funding, in thousandths of a weight unit."""

from .procurement import Award, Result, integer

SCALE = 1000


def requests(menu):
    return {m: round(t["cost"] * SCALE) for m, t in menu.items()}


def match(values, asks, slots=2, budget=100 * SCALE):
    """Exact unit-demand assignment. The pilot caps the number of books at three."""
    integer(budget, 1)
    integer(slots, 1)
    if len(values) > 3:
        raise ValueError("pilot supports up to three books")
    for cap in values.values():
        integer(cap)
        if cap > budget // slots:
            raise ValueError("market exceeds slot cap")
    for uid, row in asks.items():
        integer(uid, 1)
        if row.keys() - values.keys():
            raise ValueError("unknown market")
        for ask in row.values():
            integer(ask)

    def solve(excluded=None):
        # Keep the best assignment for each occupied subset after processing a UID.
        states = {frozenset(): (0, ())}
        for uid, row in sorted(asks.items()):
            if uid == excluded:
                continue
            for occupied, (total, wins) in list(states.items()):
                if len(occupied) >= slots:
                    continue
                for m, ask in sorted(row.items()):
                    if m in occupied or ask >= values[m]:
                        continue
                    key = occupied | {m}
                    candidate = (total + values[m] - ask, wins + ((uid, m),))
                    if key not in states or candidate > states[key]:
                        states[key] = candidate
        return max(states.values())

    surplus, winners = solve()
    awards = {}
    for uid, m in winners:
        alternative, _ = solve(uid)
        ask = asks[uid][m]
        payment = ask + surplus - alternative
        if not ask <= payment <= values[m]:
            raise ValueError("invalid pivot")
        awards[uid] = Award((m,), ask, alternative, payment)
    return Result(budget, surplus, awards)


def experiment(values, menus):
    return match(
        {m: v * SCALE for m, v in values.items()},
        {i: requests(menu) for i, menu in enumerate(menus, 1)},
    )
