"""Read-only verification of finalized testnet weights against one signed round."""

import argparse
import json
import time
from pathlib import Path
import bittensor as bt
from .testnet import prepare
from .network_round import save


def ratios_match(weights, row):
    """Subtensor may rescale u16 weights to sum to 65535 on storage."""
    expected = {int(uid): v for uid, v in weights.items() if v}
    observed = {int(uid): v for uid, v in row if v}
    if not expected or set(expected) != set(observed) or len(observed) != len(row):
        return False
    if not all(type(v) is int and 0 < v <= 65535 for v in observed.values()):
        return False
    total = sum(expected.values())
    if sum(observed.values()) < 65535 - len(row):
        return False
    return all(
        abs(observed[i] - v * sum(observed.values()) / total) <= 2
        for i, v in expected.items()
    )


def observe(client, report, receipt):
    n = report["netuid"]
    uid = receipt["uid"]
    commit = int(receipt["tx"].split("-")[0])
    if (
        receipt["netuid"] != n
        or receipt["round"] != report["round"]
        or {int(k): v for k, v in receipt["weights"].items()} != report["weights"]
        or not receipt["success"]
        or uid not in report["validators"]
        or commit < report["block"]
        or client.block_info(commit).hash != receipt["block_hash"]
    ):
        raise ValueError("receipt does not match registered signed round")
    index = int(receipt["tx"].split("-")[1])
    events = [
        e
        for e in client.query(("System", "Events"), [], block=commit)
        if e["extrinsic_idx"] == index and e["phase"] == "ApplyExtrinsic"
    ]
    commits = [
        e["attributes"]
        for e in events
        if e["module_id"] == "SubtensorModule"
        and e["event_id"] == "TimelockedWeightsCommitted"
    ]
    if len(commits) != 1 or not any(
        e["module_id"] == "System" and e["event_id"] == "ExtrinsicSuccess"
        for e in events
    ):
        raise ValueError("unconfirmed weight commitment")
    signer, subnet, commitment, reveal = commits[0]
    if (signer, subnet, reveal) != (
        report["validators"][uid],
        n,
        receipt["reveal_round"],
    ):
        raise ValueError("commitment event differs from receipt")
    b = client.finalized_block
    if b < commit:
        raise ValueError("commit not yet finalized")

    def read(field, *keys):
        return client.query(("SubtensorModule", field), [n, *keys], block=b)

    row = read("Weights", uid)
    last = read("LastUpdate")[uid]
    identity = read("Keys", uid)
    if identity != report["validators"][uid]:
        raise ValueError("signer changed")
    return dict(
        netuid=n,
        round=report["round"],
        block=b,
        block_hash=client.block_info(b).hash,
        uid=uid,
        validator=identity,
        commitment=commitment,
        tx=receipt["tx"],
        reveal_round=reveal,
        permits=read("ValidatorPermit"),
        last_update=last,
        epoch=read("SubnetEpochIndex"),
        last_epoch_block=read("LastEpochBlock"),
        commit_reveal=read("CommitRevealWeightsEnabled"),
        weights=row,
        previous_weights=client.query(
            ("SubtensorModule", "Weights"), [n, uid], block=commit - 1
        ),
        matches=last >= commit and ratios_match(report["weights"], row),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger", type=Path)
    p.add_argument("receipt", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--wait", type=int, default=0, help="maximum seconds")
    a = p.parse_args()
    ledger = json.loads(a.ledger.read_text())
    receipt = json.loads(a.receipt.read_text())
    deadline = time.monotonic() + a.wait
    while True:
        try:
            with bt.Subtensor(network="test") as c:
                report = prepare(c, receipt["netuid"], ledger)
                state = observe(c, report, receipt)
            print(json.dumps(state), flush=True)
            if state["matches"]:
                if a.out:
                    save(a.out, state)
                break
        except (bt.RpcConnectionError, TimeoutError, ConnectionError) as err:
            print(type(err).__name__, flush=True)
        if time.monotonic() >= deadline:
            raise SystemExit(1)
        time.sleep(min(75, max(1, deadline - time.monotonic())))
