"""Signed local miner offers and deterministic verification of EVM service records."""

import json
from bittensor_wallet import Keypair
from bittensor.intents import normalize
from .entry import check_entry, setup
from .procurement import Bid, clear, settle, integer


def canonical(obj):
    return json.dumps(
        json.loads(json.dumps(obj, allow_nan=False)),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def sign(key, round_id, uid, market, ask, posts):
    data = dict(
        round=round_id, uid=uid, market=market, ask=ask, txs=[p["tx"] for p in posts]
    )
    return dict(data=data, signature=key.sign(canonical(data)).hex())


def eligible(manifest, signed, events, final):
    d = signed["data"]
    uid = d["uid"]
    integer(uid)
    integer(d["ask"])
    if uid == manifest["burn_uid"] or d["round"] != manifest["round"]:
        return False
    identity = manifest["miners"][str(uid)]
    if not Keypair(ss58_address=identity["hotkey"]).verify(
        canonical(d), bytes.fromhex(signed["signature"])
    ):
        return False
    if len(d["txs"]) != 2 or len(set(d["txs"])) != 2:
        return False
    m = manifest["markets"][d["market"]]
    for branch, tx in enumerate(d["txs"]):
        q = events[tx]
        if (
            q["maker"] != identity["address"]
            or q["round"] != manifest["round"]
            or int(q["target"], 16) != m["a"]
            or q["parent"] != m["b"] * 256 + branch
            or q["lots"] < manifest["size"]
            or q["expiry"] < manifest["end"]
            or not 0 < q["bid"] <= q["ask"] < 10000
            or q["ask"] - q["bid"] > manifest["spread"]
            or q["block"] > manifest["cutoff_block"]
        ):
            return False
        if final:
            if q["opened"] > manifest["start"] or q["end"] < manifest["end"]:
                return False
            if len(q["left"]) != 2 or len(q["used"]) != 2:
                return False
            for left, used in zip(q["left"], q["used"]):
                if min(left, used) < 0 or left + used != q["lots"]:
                    return False
    return True


def validate(manifest, offers, posted, evidence=None, selection=False):
    """The event source is a trusted local EVM worker, not a miner input."""
    if "source" in manifest:
        _, reference = setup(manifest["snapshot"])
        if any(manifest["source"].get(k) != v for k, v in reference.items()):
            raise ValueError("market inputs differ from recorded snapshot")
    assigned = select(manifest) if manifest.get("mode") == "assignment" else None
    if selection:
        if assigned is None or offers or posted or evidence is not None:
            raise ValueError("invalid selection")
        return assigned
    if "source" in manifest and assigned is None:
        check_entry(manifest, offers, posted)
    before = {q["tx"]: q for q in posted}
    after = {q["tx"]: q for q in evidence or []}
    if len(before) != len(posted) or len(after) != len(evidence or []):
        raise ValueError("ambiguous transaction evidence")
    accepted = {}
    seen = {}
    delivered = set()
    for signed in offers:
        try:
            if not eligible(manifest, signed, before, False):
                continue
            d = signed["data"]
            if assigned and not conforms(manifest, signed, before, assigned):
                continue
            key = (d["uid"], d["market"])
            if key in seen:
                if seen[key] != canonical(d):
                    accepted.pop(key, None)
                    delivered.discard(key)
                continue
            seen[key] = canonical(d)
            accepted[key] = Bid(*key, d["ask"])
            if (
                evidence is not None
                and eligible(manifest, signed, after, True)
                and all(
                    all(after[tx][k] == v for k, v in before[tx].items())
                    for tx in d["txs"]
                )
            ):
                delivered.add(key)
        except (ValueError, TypeError, KeyError, IndexError):
            continue
    values = {name: m["value"] for name, m in manifest["markets"].items()}
    result = assigned or clear(
        values, accepted.values(), manifest["slots"], manifest["budget"]
    )
    if evidence is None:
        return result
    weights = settle(result, delivered, manifest["burn_uid"])
    uids, raw = normalize(list(weights), list(weights.values()))
    return dict(weights=weights, u16=dict(zip(uids, raw)), delivered=sorted(delivered))


def sheet(rid, uid, digest, choices):
    return dict(
        domain="posterior/menu/v1", round=rid, uid=uid, digest=digest, choices=choices
    )


def selection_inputs(manifest):
    return dict(
        manifest={
            k: v for k, v in manifest.items() if k not in ("start", "cutoff_block")
        },
        offers=[],
        posted=[],
        selection=True,
    )


def select(manifest):
    from .assignment import SCALE, experiment

    source = manifest["source"]
    books = source["books"]
    values = {m: terms["value"] for m, terms in books.items()}
    roster = manifest["miners"]
    if (
        set(roster) != {"1", "2", "3", "4"}
        or len({m["hotkey"] for m in roster.values()}) != 4
        or manifest["budget"] != 100 * SCALE
        or manifest["slots"] != 2
        or manifest["size"] != 10000
        or manifest["spread"] != 400
        or manifest["burn_uid"] != 0
        or len(source["menus"]) != 4
    ):
        raise ValueError("invalid assignment configuration")
    expected = {
        name: dict(
            a=source["ids"][m["target"]],
            b=source["ids"][m["condition"]],
            value=m["value"] * SCALE,
        )
        for name, m in books.items()
    }
    if expected != manifest["markets"]:
        raise ValueError("changed assignment market")
    for uid, (choices, sig) in enumerate(
        zip(source["menus"], source["signatures"], strict=True), 1
    ):
        message = sheet(manifest["round"], uid, source["digest"], choices)
        if not Keypair(ss58_address=roster[str(uid)]["hotkey"]).verify(
            canonical(message), bytes.fromhex(sig)
        ):
            raise ValueError("invalid signed menu")
        for name, terms in choices.items():
            w = terms["width"]
            integer(w, 1)
            if (
                w > 200
                or len(terms["mid"]) != 2
                or terms["cost"] < 0
                or round(terms["cost"], 3) != terms["cost"]
            ):
                raise ValueError("bad menu")
            for mid in terms["mid"]:
                integer(mid, w + 1)
                if mid + w >= 10000:
                    raise ValueError("outside tick range")
    result = experiment(values, source["menus"])
    if source["profile"] != [
        result.awards[i].markets[0] if i in result.awards else None for i in range(1, 5)
    ]:
        raise ValueError("assignment mismatch")
    return result


def conforms(manifest, signed, events, result):
    d = signed["data"]
    award = result.awards.get(d["uid"])
    if not award or award.ask != d["ask"] or award.markets != (d["market"],):
        return False
    terms = manifest["source"]["menus"][d["uid"] - 1][d["market"]]
    return all(
        (events[tx]["bid"], events[tx]["ask"], events[tx]["lots"])
        == (p - terms["width"], p + terms["width"], manifest["size"])
        for tx, p in zip(d["txs"], terms["mid"], strict=True)
    )
