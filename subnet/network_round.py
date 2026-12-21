"""Generate signed Testnet evidence. Submission always requires an explicit flag."""

import argparse
from pathlib import Path
import json
import bittensor as bt
from .local import Local
from .testnet import inspect, prepare, publish
from .audit import verify


def record(client, netuid, wallet, discovery=None):
    reg = inspect(client, netuid, range(1, 6))
    lab = Local(wallet=wallet, registry=reg, discovery=discovery)
    try:
        if discovery:
            for name, m in lab.markets.items():
                if m["quotes"]:
                    for i in [0, 1]:
                        lab.buy(name, i, True, 1000, 9999)
                        lab.buy(name, i, False, 500, 9999)
        else:
            lab.buy("1-2", 0, True, 1000, 6600)
            lab.buy("1-3", 1, False, 500, 6300)
        lab.close()
        lab.resolve({i: True for i in lab.events})
        ledger = dict(**lab.state(), posted=lab.posts, evidence=lab.evidence)
        verify(ledger)
        return ledger
    finally:
        lab.stop()


def save(path, data):
    with path.open("x") as out:
        json.dump(data, out, indent=2)
        out.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netuid", type=int)
    parser.add_argument("path", type=Path)
    parser.add_argument("--wallet", required=True)
    parser.add_argument("--submit", choices=["owner", "validator"])
    parser.add_argument("--discovery", type=Path)
    args = parser.parse_args()
    with bt.Subtensor(network="test") as client:
        if args.path.exists():
            ledger = json.loads(args.path.read_text())
        else:
            ledger = record(
                client,
                args.netuid,
                args.wallet,
                json.loads(args.discovery.read_text()) if args.discovery else None,
            )
            save(args.path, ledger)
        report = prepare(client, args.netuid, ledger)
        print(json.dumps(report), flush=True)
        if args.submit:
            receipt = args.path.with_suffix("." + args.submit + ".json")
            if receipt.exists():
                raise FileExistsError(receipt)
            tx = publish(client, report, args.wallet, args.submit)
            data = dict(
                netuid=args.netuid,
                round=report["round"],
                uid=0 if args.submit == "owner" else 5,
                tx=tx.extrinsic_id,
                block_hash=tx.block_hash,
                success=tx.success,
                reveal_round=tx.data.get("reveal_round"),
                weights=report["weights"],
            )
            print(json.dumps(data), flush=True)
            save(receipt, data)


if __name__ == "__main__":
    main()
