"""Save a small public Gamma snapshot for offline sensitivity analysis."""

import json
from urllib.request import urlopen
from datetime import datetime, timezone

URL = "https://gamma-api.polymarket.com/markets?active=true&closed=false&order=volume24hr&ascending=false&limit=100"
QUESTIONS = {
    "BTC": "Will Bitcoin dip to $35,000 by December 31, 2026?",
    "ETH": "Will Ethereum dip to $1,300 in December?",
    "SOL": "Will Solana dip to $40 in December?",
    "CUBA": "Cuban regime falls by December 31, 2026?",
    "US": "Will the U.S. invade Cuba in 2026?",
}

if __name__ == "__main__":
    with urlopen(URL, timeout=15) as response:
        rows = json.load(response)
    markets = {}
    for symbol, question in QUESTIONS.items():
        matches = [r for r in rows if r["question"] == question]
        if len(matches) != 1:
            raise SystemExit(
                f"Expected exactly one match in current top 100 for {question}"
            )
        markets[symbol] = {
            k: matches[0][k]
            for k in ("id", "question", "conditionId", "volume24hr", "updatedAt")
        }
    print(
        json.dumps(
            dict(
                source=URL,
                fetched=datetime.now(timezone.utc).isoformat(),
                markets=markets,
            ),
            indent=2,
        )
    )
