"""Replay a local auction fixture, without keys, signing or chain writes."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from .procurement import Bid, clear, settle


def replay(data):
    bids = [Bid(**row) for row in data["bids"]]
    if any(b.uid == data["burn_uid"] for b in bids):
        raise ValueError("owner burn UID is reserved")
    result = clear(data["values"], bids, data["slots"], data["budget"])
    evidence = {(row["uid"], row["market"]) for row in data["delivered"]}
    return {**asdict(result), "weights": settle(result, evidence, data["burn_uid"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "fixture",
        type=Path,
        nargs="?",
        default=Path(__file__).parent / "examples/round.json",
    )
    print(
        json.dumps(
            replay(json.loads(parser.parse_args().fixture.read_text())), indent=2
        )
    )
