"""Re-execute the two public ledgers with disposable keys on fresh local EVMs."""

from pathlib import Path
import argparse
import json
from .local import Local, ROOT
from .audit import verify
from .validator import canonical


def compare(label, actual, expected):
    if canonical(actual) != canonical(expected):
        raise ValueError(f"{label} differs from signed run")


def fields(rows, names):
    return [{k: r[k] for k in names.split()} for r in rows]


def reproduce(data):
    verify(data)
    original = data["manifest"]
    lab = Local(discovery=original.get("snapshot"))
    try:
        compare("assignment", lab.result, data["auction"])
        compare(
            "book",
            fields(lab.posts, "id parent target bid ask lots"),
            fields(data["posted"], "id parent target bid ask lots"),
        )
        for t in data["trades"]:
            lab.buy(t["market"], t["branch"], t["yes"], t["lots"], 9999)
        lab.close()
        compare(
            "inventory",
            fields(lab.evidence, "id left used"),
            fields(data["evidence"], "id left used"),
        )
        compare("weights", lab.report, data["report"])
        lab.resolve({int(i): outcome for i, outcome in data["results"].items()})
        keys = "id uid market branch yes child lots balance cost cash fee payout"
        compare(
            "fills and redemptions",
            fields(lab.trades, keys),
            fields(data["trades"], keys),
        )
        verify(dict(**lab.state(), posted=lab.posts, evidence=lab.evidence))
        return dict(
            round=original["round"],
            orders=len(lab.posts),
            fills=len(lab.trades),
            weights=lab.report["weights"],
        )
    finally:
        lab.stop()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "ledgers",
        nargs="*",
        type=Path,
        default=[ROOT / "demo" / f for f in ("testnet.json", "market-testnet.json")],
    )
    for path in cli.parse_args().ledgers:
        print(json.dumps(reproduce(json.loads(path.read_text()))), flush=True)
