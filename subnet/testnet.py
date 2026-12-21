"""Read the finalized test metagraph and prepare or explicitly submit target weights."""

import argparse
import json
from pathlib import Path
import bittensor as bt
from bittensor.intents import normalize
from .audit import verify


def inspect(client, netuid, uids):
    if (
        client.network != "test"
        or client.endpoint.split("/")[2].split(":")[0] != "test.finney.opentensor.ai"
    ):
        raise ValueError("only the Bittensor test endpoint is permitted")
    block = client.finalized_block

    def read(field, *keys):
        return client.query(("SubtensorModule", field), [netuid, *keys], block=block)

    if not read("NetworksAdded"):
        raise ValueError("unknown subnet")
    owner = read("SubnetOwnerHotkey")
    burn = read("Uids", owner)
    if burn is None or read("Keys", burn) != owner:
        raise ValueError("no registered owner hotkey")
    keys = {}
    for uid in sorted(set(uids) - {burn}):
        key = read("Keys", uid)
        if not key or read("Uids", key) != uid:
            raise ValueError(f"not registered: {uid}")
        keys[uid] = key
    return dict(
        block=block,
        netuid=netuid,
        burn_uid=burn,
        owner=owner,
        hotkeys=keys,
        tempo=read("Tempo"),
    )


def prepare(client, netuid, ledger):
    """Only registered signers can be bound to the exact UIDs in an audited round."""
    weights = verify(ledger)["weights"]
    m = ledger["manifest"]
    if m.get("network") != "test" or m.get("netuid") != netuid:
        raise ValueError("round was not signed for this test subnet")
    identities = {int(uid): record["hotkey"] for uid, record in m["miners"].items()}
    registration = inspect(client, netuid, identities)
    if (
        registration["hotkeys"] != identities
        or m["burn_uid"] != registration["burn_uid"]
        or registration["owner"] != m["owner"]
        or len(set(identities.values())) != len(identities)
    ):
        raise ValueError("participant mismatch")
    if sum(weights.values()) != m["budget"]:
        raise ValueError("unbalanced weights")
    if len(m.get("validator_uids", [])) != 2:
        raise ValueError("missing validator registrations")
    validators = dict(zip(m["validator_uids"], m["validators"], strict=True))
    check_validators(client, registration, validators)
    return dict(
        registration,
        validators=validators,
        network="test",
        weights=weights,
        block=m["block"],
        round=m["round"],
    )


def check_validators(client, registration, validators):
    if len(validators) != 2 or len(set(validators.values())) != 2:
        raise ValueError("two registered checks required")
    for uid, key in validators.items():
        if (
            client.query(
                ("SubtensorModule", "Keys"),
                [registration["netuid"], int(uid)],
                block=registration["block"],
            )
            != key
        ):
            raise ValueError("validator registration changed")


def publish(client, report, wallet=None, hotkey=None):
    if report["network"] != "test":
        raise ValueError("refusing non-test report")
    weights = {int(k): v for k, v in report["weights"].items()}
    keys = {int(k): v for k, v in report["hotkeys"].items()}
    burn = report["burn_uid"]
    if not weights or not all(type(v) is int and v > 0 for v in weights.values()):
        raise ValueError("invalid weights")
    if set(weights) - {burn} - keys.keys() or burn in keys:
        raise ValueError("unbound miner")
    netuid = report["netuid"]
    current = inspect(client, netuid, keys)
    if (
        current["burn_uid"] != burn
        or current["hotkeys"] != keys
        or current["owner"] != report["owner"]
    ):
        raise ValueError("registration changed, recompute")
    if not 0 <= current["block"] - report["block"] <= current["tempo"]:
        raise ValueError("stale or future report")
    if wallet is None:
        return normalize(list(weights), list(weights.values()))
    if not hotkey:
        raise ValueError("missing validator hotkey")
    from bittensor_wallet import Wallet

    validators = {int(k): v for k, v in report["validators"].items()}
    check_validators(client, current, validators)
    key = Wallet(name=wallet, hotkey=hotkey).hotkey.ss58_address
    permits = client.query(
        ("SubtensorModule", "ValidatorPermit"), [netuid], block=current["block"]
    )
    if not any(key == k and permits[i] for i, k in validators.items()):
        raise ValueError("signer must have a permit and attest this round")
    return bt.set_weights(netuid, weights, wallet=wallet, hotkey=hotkey, network="test")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netuid", type=int)
    parser.add_argument("--uids", nargs="*", type=int, default=[])
    parser.add_argument("--report", type=Path, help="audited testnet round log")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--wallet")
    parser.add_argument("--hotkey")
    args = parser.parse_args()
    if args.submit and not (args.report and args.wallet and args.hotkey):
        parser.error("submission requires report, wallet and hotkey")
    with bt.Subtensor(network="test") as client:
        if args.report:
            report = prepare(client, args.netuid, json.loads(args.report.read_text()))
            print(
                publish(
                    client, report, args.wallet if args.submit else None, args.hotkey
                )
            )
        else:
            print(json.dumps(inspect(client, args.netuid, args.uids), indent=2))
