"""One funded book per dealer. Strict best responses under complete information."""

from functools import lru_cache
import hashlib
import json
from statistics import correlation, median
from .discovery import branches, midpoint, Plan
from .procurement import Bid, clear


def changes(market):
    prices = dict(market["history"])
    return {t: p - prices[t - 3600] for t, p in prices.items() if t - 3600 in prices}


def signal(a, b):
    x, y = changes(a), changes(b)
    hours = sorted(x.keys() & y.keys())
    if len(hours) < 24 or any(len({s[h] for h in hours}) < 2 for s in (x, y)):
        return 0
    return round(100 * correlation([x[h] for h in hours], [y[h] for h in hours]))


def setup(data):
    markets = data["markets"]
    if len(data["pairs"]) != 3 or len(data["plans"]) != 4:
        raise ValueError("need three markets and four dealers")
    records = {}
    events = {}
    ids = {}
    peak = max(p["demand"] for p in data["pairs"])
    for p in data["pairs"]:
        target, condition = p["target"], p["condition"]
        a, b = markets[target], markets[condition]
        if (
            target == condition
            or a["conditionId"] == b["conditionId"]
            or b["end"] > a["end"]
        ):
            raise ValueError("invalid event pair")
        for key in (target, condition):
            i = ids.setdefault(key, len(ids) + 1)
            events[i] = (markets[key]["question"], midpoint(markets[key]))
        name = f"{ids[target]}-{ids[condition]}"
        if name in records or not 0 < p["demand"] <= peak:
            raise ValueError("invalid demand or duplicate")
        records[name] = dict(
            a=midpoint(a),
            b=midpoint(b),
            target=target,
            condition=condition,
            value=max(1, round(50 * p["demand"] / peak)),
            rho=signal(a, b),
        )
    plans = []
    for raw in data["plans"]:
        p = Plan.model_validate({k: raw[k] for k in Plan.model_fields})
        if sorted(p.rank) != [0, 1, 2] or max(map(abs, p.strength)) > 75:
            raise ValueError("invalid agent plan")
        plans.append(p.model_dump(exclude={"reason"}))
    digest = hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    return events, dict(
        digest=digest,
        fetched=data["fetched"],
        model=data["model"],
        ids=ids,
        books=records,
        plans=plans,
    )


def menu(books, plan, rate):
    """Rates are simulated net entry costs per 100 units of parent collateral."""
    choices = {}
    for i, (name, m) in enumerate(books.items()):
        s = round((plan["strength"][i] + m["rho"]) / 2)
        mid = branches(m["a"], m["b"], s)
        w = min(plan["width"], min(mid) - 1, 9999 - max(mid))
        if w < 1:
            continue
        collateral = 100 * (1 - 2 * w / 10000)
        cost = round(rate * collateral / 100 * (1 + 0.25 * plan["rank"].index(i)), 3)
        choices[name] = dict(
            mid=mid, width=w, cost=cost, collateral=round(collateral, 2)
        )
    return choices


@lru_cache(maxsize=4096)
def allocation(values, profile):
    bids = [Bid(i, name, 0) for i, name in enumerate(profile, 1) if name]
    return clear(dict(values), bids, 2, 100)


def respond(uid, values, choices, profile):
    payoffs = {None: 0}
    for market, terms in choices.items():
        trial = profile.copy()
        trial[uid - 1] = market
        award = allocation(tuple(values.items()), tuple(trial)).awards.get(uid)
        payoffs[market] = round((award.payment if award else 0) - terms["cost"], 3)
    current = profile[uid - 1]
    best = max(payoffs, key=payoffs.get)
    return best if payoffs[best] > payoffs[current] else current


def converge(order, choose):
    profile = [None] * 4
    trace = []
    seen = set()
    while tuple(profile) not in seen:
        seen.add(tuple(profile))
        previous = len(trace)
        for uid in order:
            action = choose(uid, profile.copy())
            if action != profile[uid - 1]:
                trace.append([uid, action])
                profile[uid - 1] = action
        if previous == len(trace):
            return profile, trace
    raise ValueError("entry cycle")


def prices(source, i):
    m = list(source["books"].values())[i]
    s = median(p["strength"][i] for p in source["plans"])
    return branches(m["a"], m["b"], round((s + m["rho"]) / 2))


def replay(source):
    books = source["books"]
    values = {name: m["value"] for name, m in books.items()}
    menus = [
        menu(books, p, r) for p, r in zip(source["plans"], source["rates"], strict=True)
    ]
    profile, trace = converge(
        range(1, 5), lambda uid, p: respond(uid, values, menus[uid - 1], p)
    )
    if (
        menus != source["menus"]
        or profile != source["profile"]
        or trace != source["trace"]
    ):
        raise ValueError("entry trace mismatch")
    return profile, menus


def check_entry(manifest, offers, posted):
    source = manifest["source"]
    profile, menus = replay(source)
    books = source["books"]
    expected = {
        name: dict(
            a=source["ids"][m["target"]],
            b=source["ids"][m["condition"]],
            value=m["value"],
        )
        for name, m in books.items()
    }
    if expected != manifest["markets"] or (
        manifest["slots"],
        manifest["budget"],
        manifest["size"],
    ) != (2, 100, 10000):
        raise ValueError("inconsistent experiment settings")
    events = {q["tx"]: q for q in posted}
    actual = []
    for signed in offers:
        d = signed["data"]
        i = d["uid"] - 1
        name = d["market"]
        if not 0 <= i < 4 or name != profile[i] or d["ask"] != 0:
            raise ValueError("unexpected bid")
        actual.append(i)
        terms = menus[i][name]
        for tx, mid in zip(d["txs"], terms["mid"], strict=True):
            q = events[tx]
            if (q["bid"], q["ask"], q["lots"]) != (
                mid - terms["width"],
                mid + terms["width"],
                10000,
            ):
                raise ValueError("order differs from strategy")
    if sorted(actual) != [i for i, name in enumerate(profile) if name]:
        raise ValueError("incomplete strategy execution")
