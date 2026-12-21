"""Locate and verify the stored weight transition for the recorded test subnet."""

import argparse
import json
from pathlib import Path
import bittensor as bt
from .audit import verify
from .check_network import ratios_match
from .network_round import save


def transition(client, ledger, receipt, snapshot):
    """For an initially empty row and one commitment in the interval."""
    manifest = ledger["manifest"]
    n, uid = manifest["netuid"], receipt["uid"]
    expected = verify(ledger)["weights"]
    first = int(receipt["tx"].split("-")[0])
    last = snapshot["block"]
    if (
        client.network != "test"
        or manifest["network"] != "test"
        or manifest["round"] != receipt["round"]
        or receipt["round"] != snapshot["round"]
        or n != receipt["netuid"]
        or uid != snapshot["uid"]
        or last > client.finalized_block
        or client.block_info(last).hash != snapshot["block_hash"]
    ):
        raise ValueError("unbound observation")

    def read(field, block, *keys):
        return client.query(("SubtensorModule", field), [n, *keys], block=block)

    def row(b):
        return read("Weights", b, uid)

    if row(first - 1) or not ratios_match(expected, row(last)):
        raise ValueError("unexpected endpoints")
    lo, hi = first - 1, last
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if row(mid):
            hi = mid
        else:
            lo = mid
    before, after = row(lo), row(hi)
    if (
        before
        or not ratios_match(expected, after)
        or read("Keys", hi, uid) != snapshot["validator"]
    ):
        raise ValueError("weight transition not found")
    return dict(
        netuid=n,
        uid=uid,
        round=manifest["round"],
        commit=first,
        previous_block=lo,
        previous=before,
        block=hi,
        block_hash=client.block_info(hi).hash,
        weights=after,
        last_update=read("LastUpdate", hi)[uid],
        epoch=read("SubnetEpochIndex", hi),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ledger", type=Path)
    cli.add_argument("receipt", type=Path)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    with bt.Subtensor(network="test") as c:
        data = transition(
            c,
            *(
                json.loads(p.read_text())
                for p in (args.ledger, args.receipt, args.snapshot)
            ),
        )
    print(json.dumps(data))
    if args.out:
        save(args.out, data)
