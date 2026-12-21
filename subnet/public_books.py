"""Public order book reads. No exchange credentials, account access or orders."""

import time
from decimal import Decimal
import httpx

ROOT = "https://data-api.polymarket.com/v2"


def get(client, url, params):
    for attempt in range(3):
        try:
            r = client.get(url, params=params)
            if r.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                r.raise_for_status()
                if "json" not in r.headers.get("content-type", ""):
                    raise ValueError("exchange returned a non-JSON response")
                return r.json()
            delay = r.headers.get("retry-after", "")
            if delay and (not delay.isdigit() or int(delay) > 5):
                r.raise_for_status()
            time.sleep(int(delay) if delay else 0.4 * 2**attempt)
        except httpx.TransportError:
            if attempt == 2:
                raise
            time.sleep(0.4 * 2**attempt)


def levels(rows, reverse=False):
    depth = {}
    for row in rows:
        price, size = Decimal(row["price"]), Decimal(row["size"])
        if (
            not price.is_finite()
            or not size.is_finite()
            or not 0 < price < 1
            or size <= 0
        ):
            raise ValueError("invalid level")
        depth[price] = depth.get(price, 0) + size
    if not depth:
        raise ValueError("empty book side")
    return sorted(depth.items(), reverse=reverse)


def fill(book, quantity):
    """Quote an exact number of shares, including partial last levels."""
    left = Decimal(str(quantity))
    if not left.is_finite() or left <= 0:
        raise ValueError("invalid size")
    total = Decimal(0)
    for price, size in book:
        take = min(size, left)
        total += take * price
        left -= take
        if not left:
            break
    done = Decimal(str(quantity)) - left
    return dict(
        shares=float(done),
        unfilled=float(left),
        cash=float(total),
        vwap=float(total / done) if done else None,
    )


def history(client, token):
    result = get(
        client,
        ROOT + "/prices-history",
        dict(tokenId=token, interval="1w", bucketSeconds=3600),
    )
    points = {
        int(item["timestamp"]): float(item["price"])
        for item in result["data"]
        if item["resolution_seconds"] == 3600
    }
    if not all(0 <= p <= 1 for p in points.values()):
        raise ValueError("invalid history")
    return sorted(points.items())
