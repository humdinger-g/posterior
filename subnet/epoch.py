"""Read the network's post-consensus state at a historical finalized block."""

import argparse
import json
from pathlib import Path
import bittensor as bt
from .network_round import save


def read_epoch(client, netuid, block):
    if client.network != "test" or block > client.finalized_block:
        raise ValueError("use a finalized testnet block")

    def get(field, *keys):
        return client.query(("SubtensorModule", field), [netuid, *keys], block=block)

    result = {
        field: get(field)
        for field in (
            "LastEpochBlock",
            "SubnetEpochIndex",
            "ValidatorPermit",
            "Incentive",
            "Emission",
            "Consensus",
            "Dividends",
        )
    }
    result.update(
        netuid=netuid,
        block=block,
        block_hash=client.block_info(block).hash,
        hotkeys=[get("Keys", i) for i in range(len(result["Incentive"]))],
        rows={
            i: get("Weights", i)
            for i, permitted in enumerate(result["ValidatorPermit"])
            if permitted
        },
    )
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("netuid", type=int)
    cli.add_argument("block", type=int)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    with bt.Subtensor(network="test") as c:
        data = read_epoch(c, args.netuid, args.block)
    print(json.dumps(data))
    if args.out:
        save(args.out, data)
