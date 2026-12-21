"""Reproducible, read-only Polymarket parent-market observations."""

from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import httpx

IDS = {
    "BTC": "701503",
    "ETH": "7612115",
    "SOL": "7494930",
    "CUBA": "1553591",
    "US": "1107878",
}
PAIRS = [("BTC", "SOL"), ("ETH", "SOL"), ("CUBA", "US")]
PATH = Path(__file__).parent / "examples" / "parents.json"


def bounds(a, b):
    if not 0 <= a <= 1 or not 0 < b < 1:
        raise ValueError("unusable midpoint")
    return max(0, (a + b - 1) / b), min(1, a / b)


def analyze(markets):
    def midpoint(m):
        return (Decimal(str(m["bestBid"])) + Decimal(str(m["bestAsk"]))) / 2

    pairs = []
    for target, condition in PAIRS:
        a, b = markets[target], markets[condition]
        lo, hi = bounds(midpoint(a), midpoint(b))
        pairs.append(
            dict(pair=target + " | " + condition, low=float(lo), high=float(hi))
        )
    return pairs


def load():
    data = json.loads(PATH.read_text())
    return dict(**data, pairs=analyze(data["markets"]))


def fetch():
    markets = {}
    with httpx.Client(timeout=12, trust_env=False) as client:
        for symbol, ident in IDS.items():
            url = "https://gamma-api.polymarket.com/markets/" + ident
            r = client.get(url).raise_for_status().json()
            if (
                str(r["id"]) != ident
                or not r["acceptingOrders"]
                or r["closed"]
                or json.loads(r["outcomes"]) != ["Yes", "No"]
                or not 0 < r["bestBid"] <= r["bestAsk"] < 1
            ):
                raise ValueError(f"{symbol} is not an open two-sided YES/NO market")
            fields = (
                "id",
                "question",
                "conditionId",
                "bestBid",
                "bestAsk",
                "volume24hr",
                "updatedAt",
                "endDate",
            )
            markets[symbol] = dict(source=url, **{k: r[k] for k in fields})
    analyze(markets)
    return dict(fetched=datetime.now(timezone.utc).isoformat(), markets=markets)


if __name__ == "__main__":
    print(json.dumps(fetch(), indent=2))
