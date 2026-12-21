"""Offline sensitivity experiment only. Quotes and requested subsidies are synthetic."""

from decimal import Decimal
import json
from pathlib import Path
from .procurement import Bid, clear

PAIRS = {"BTC|SOL": 18, "ETH|SOL": 14, "CUBA|US": 10}
BUDGET, SLOTS = 100, 2


def compare(markets):
    # Both YES and NO branches of the second symbol are part of the service.
    volumes = {
        name: min(Decimal(str(markets[s]["volume24hr"])) for s in name.split("|"))
        for name in PAIRS
    }
    peak = max(volumes.values())
    if min(volumes.values()) < 0 or peak <= 0:
        raise ValueError("need nonnegative volumes and a positive maximum")
    cap = BUDGET // SLOTS
    scenarios = {
        "equal": dict.fromkeys(PAIRS, cap),
        "lower_parent_volume": {m: int(cap * v / peak) for m, v in volumes.items()},
    }
    bids = [Bid(i, name, ask) for i, (name, ask) in enumerate(PAIRS.items(), 1)]
    for label, values in scenarios.items():
        result = clear(values, bids, SLOTS, BUDGET)
        yield label, values, {a.markets[0]: a.payment for a in result.awards.values()}


if __name__ == "__main__":
    raw = json.loads(
        (Path(__file__).parent / "examples/gamma.json").read_text(), parse_float=Decimal
    )
    print("Gamma snapshot", raw["fetched"], "Synthetic asks", PAIRS)
    for label, values, paid in compare(raw["markets"]):
        print(label, "caps", values, "awards if delivered", paid)
