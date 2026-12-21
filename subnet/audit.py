"""Recompute the signed round ledger from a saved /api/audit response."""

import json
import sys
from dataclasses import asdict
from .nodes import check_votes
from .entry import setup
from .validator import validate, canonical, eligible, selection_inputs


def verify(data):
    if "source" in data["manifest"]:
        events, _ = setup(data["manifest"]["snapshot"])
        if canonical(events) != canonical(data["events"]):
            raise ValueError("event labels differ from snapshot")
    args = (data["manifest"], data["offers"], data["posted"])
    result = asdict(validate(*args))
    if canonical(result) != canonical(data["auction"]):
        raise ValueError("auction does not match signed bids")
    events = {q["tx"]: q for q in data["posted"]}
    if not all(
        eligible(data["manifest"], signed, events, False) for signed in data["offers"]
    ):
        raise ValueError("invalid signed offer")
    if data["evidence"] is None:
        raise ValueError("close the round before auditing")
    report = validate(*args, data["evidence"])
    if canonical(report) != canonical(data["report"]):
        raise ValueError("weights do not match delivery records")
    manifest = data["manifest"]
    if manifest.get("mode") == "assignment":
        check_votes(
            manifest["validators"],
            selection_inputs(manifest),
            result,
            data["receipts"]["selection"],
        )
    inputs = dict(
        manifest=manifest,
        offers=data["offers"],
        posted=[p for p in data["posted"] if p["block"] <= manifest["cutoff_block"]],
    )
    check_votes(manifest["validators"], inputs, result, data["receipts"]["auction"])
    inputs.update(posted=data["posted"], evidence=data["evidence"])
    check_votes(manifest["validators"], inputs, report, data["receipts"]["report"])
    return report


if __name__ == "__main__":
    print(json.dumps(verify(json.load(sys.stdin)), indent=2))
