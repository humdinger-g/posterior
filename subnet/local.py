"""Local demo. No real assets, signatures or network submissions leave the host."""

import json
import math
import secrets
import subprocess
from dataclasses import asdict
from pathlib import Path
from .nodes import Cluster, child_env
from .entry import setup, converge, prices
from .validator import validate, selection_inputs
from .assignment import experiment, SCALE

ROOT = Path(__file__).resolve().parents[1]
# Fixed educational prices in basis points. These are not live order books.
EVENTS = {
    1: ("Will Argentina beat France in the World Cup final?", 4900),
    2: ("Will Messi start the final?", 6000),
    3: ("Will the final go to extra time?", 4600),
    4: ("Will Argentina score first?", 5600),
    5: ("Will the economy enter recession?", 2800),
    6: ("Will the central bank cut rates?", 4100),
}
SEED = [(1, 2, 50, 6500, 2500), (1, 3, 40, 6100, 3900), (5, 6, 30, 4400, 1700)]


def entropy(p):
    return -sum(x * math.log2(x) for x in (p, 1 - p) if x)


def information(b, prices):
    w = b / 10000
    x, y = [p / 10000 for p in prices]
    return max(0, entropy(w * x + (1 - w) * y) - w * entropy(x) - (1 - w) * entropy(y))


class Local:
    def __init__(self, *, wallet=None, registry=None, discovery=None, assignment=True):
        self.registry = registry
        if bool(wallet) != bool(registry):
            raise ValueError("test wallet and registration must be supplied together")
        self.proc = subprocess.Popen(
            ["node", "contracts/engine.mjs"],
            cwd=ROOT,
            env=child_env(),
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        self.cluster = None
        try:
            self.cluster = Cluster(wallet)
            self.reset(discovery=discovery, assignment=assignment)
        except BaseException:
            self.stop()
            raise

    def stop(self):
        if self.cluster:
            self.cluster.stop()
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()

    def call(self, op, **kwargs):
        self.proc.stdin.write(json.dumps(dict(op=op, **kwargs)) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("EVM worker stopped")
        response = json.loads(line)
        if "error" in response:
            raise ValueError(response["error"])
        return response["data"]

    def reset(
        self,
        asks=None,
        discovery=None,
        assignment=True,
        unavailable=(),
        rates=(8, 11, 7, 13),
    ):
        events, source = setup(discovery) if discovery else (EVENTS, None)
        self.events = events
        env = self.call("init")
        self.cluster.rpc_port = env["rpcPort"]
        self.receipts = {}
        self.manifest = dict(
            round="0x" + secrets.token_hex(32),
            budget=100,
            slots=2,
            burn_uid=0,
            size=10000,
            spread=400,
            end=env["start"] + 86400,
            book=env["book"],
            miners={
                str(i): dict(hotkey=k, address=env["accounts"][i])
                for i, k in enumerate(self.cluster.keys[:4], 1)
            },
            markets={},
            validators=self.cluster.keys[4:],
        )
        if self.registry:
            reg = self.registry
            if (
                reg["burn_uid"] != 0
                or reg["owner"] != self.cluster.keys[4]
                or [reg["hotkeys"][uid] for uid in range(1, 6)]
                != self.cluster.keys[:4] + self.cluster.keys[5:]
            ):
                raise ValueError("wallet roles do not match test registrations")
            self.manifest.update(
                network="test",
                netuid=reg["netuid"],
                block=reg["block"],
                owner=reg["owner"],
                validator_uids=[0, 5],
            )
        self.markets = {}
        self.posts = []
        self.offers = []
        self.trades = []
        self.results = {}
        self.evidence = None
        self.report = None
        if source:
            self.manifest["snapshot"] = discovery
            self.market_round(source, assignment, unavailable, list(rates))
            return
        for a, b, v, x, y in SEED:
            self.add(a, b, v, [x, y])
        self.auction(asks or [12, 20, 14, 10])

    def market_round(self, source, assignment, unavailable, rates):
        rid = self.manifest["round"]
        books = source["books"]
        menus = [
            self.cluster.call(
                i,
                op="enter",
                round=rid,
                books=books,
                strategy=plan,
                rate=rates[i],
                assignment=assignment,
                digest=source["digest"],
            )
            for i, plan in enumerate(source["plans"])
        ]
        if assignment:
            self.manifest.update(mode="assignment", budget=100 * SCALE)
            source["signatures"] = [x["signature"] for x in menus]
            menus = [x["menu"] for x in menus]
            result = experiment({k: m["value"] for k, m in books.items()}, menus)
            profile = [
                result.awards[i].markets[0] if i in result.awards else None
                for i in range(1, 5)
            ]
            source.update(profile=profile, menus=menus)
        else:
            profile, trace = converge(
                range(1, 5),
                lambda uid, p: self.cluster.call(
                    uid - 1, op="choose", round=rid, profile=p
                ),
            )
            source.update(rates=rates, profile=profile, trace=trace, menus=menus)
        self.manifest["source"] = source
        for i, (name, m) in enumerate(books.items()):
            mid = (
                menus[profile.index(name)][name]["mid"]
                if name in profile
                else prices(source, i)
            )
            self.add(
                *map(int, name.split("-")),
                m["value"] * (SCALE if assignment else 1),
                mid,
            )
        if assignment:
            self.receipts["selection"] = self.cluster.confirm(
                selection_inputs(self.manifest), asdict(result)
            )
        for uid, name in enumerate(profile, 1):
            if name and not (assignment and uid in unavailable):
                self.post(name, uid, result.awards[uid].ask if assignment else 0, None)
        self.finish()

    def add(self, a, b, value=0, prices=None):
        if self.evidence is not None:
            raise ValueError("Round has ended")
        if a == b or a not in self.events or b not in self.events:
            raise ValueError("Choose two different events")
        name = f"{a}-{b}"
        if name in self.markets:
            raise ValueError("This market already exists")
        if not prices:
            p = self.events[a][1]
            prices = [p, p]
        self.markets[name] = dict(
            a=a,
            b=b,
            mid=prices,
            mi=information(self.events[b][1], prices),
            fees=0,
            reward=0,
            quotes=[],
            value=value,
        )
        if value:
            self.manifest["markets"][name] = dict(a=a, b=b, value=value)
        return name

    def post(self, name, uid, ask, width):
        m = self.markets[name]
        pair = []
        terms = (
            [[p - width, p + width] for p in m["mid"]]
            if ask is None
            else self.cluster.call(
                uid - 1,
                op="plan",
                market=name,
                mid=m["mid"],
                ask=ask,
                maker=self.manifest["miners"][str(uid)]["address"],
                round=self.manifest["round"],
                lots=self.manifest["size"],
            )
        )
        for i, (bid, offer) in enumerate(terms):
            q = self.call(
                "post",
                round=self.manifest["round"],
                uid=uid,
                a=m["a"],
                b=m["b"],
                branch=i,
                bid=bid,
                ask=offer,
                lots=self.manifest["size"],
            )
            pair.append(q)
            self.posts.append(q)
            m["quotes"].append(dict(**q, uid=uid, branch=i, remaining=[q["lots"]] * 2))
        if ask is not None:
            self.offers.append(self.cluster.call(uid - 1, op="sign", posts=pair))

    def auction(self, asks):
        for name, uid in [
            ("1-2", 1),
            ("1-2", 2),
            ("1-3", 3),
            ("5-6", 4),
        ]:
            self.post(name, uid, asks[uid - 1], None)
        self.finish()

    def finish(self):
        self.manifest["cutoff_block"] = max((p["block"] for p in self.posts), default=0)
        self.manifest["start"] = self.call("time")
        inputs = dict(manifest=self.manifest, offers=self.offers, posted=self.posts)
        self.result = asdict(validate(**inputs))
        self.receipts["auction"] = self.cluster.confirm(inputs, self.result)

    def buy(self, name, branch, yes, lots, limit):
        if self.evidence is not None:
            raise ValueError("Round has ended")
        if not 0 < lots <= 10000 or branch not in (0, 1):
            raise ValueError("Invalid order")
        m = self.markets[name]
        book = [
            q
            for q in m["quotes"]
            if q["branch"] == branch and q["remaining"][int(not yes)] >= lots
        ]
        if not book:
            raise ValueError("Insufficient depth on a single quote")

        def price(q):
            return q["ask"] if yes else 10000 - q["bid"]

        q = min(book, key=price)
        if price(q) > limit:
            raise ValueError("Price moved above limit")
        f = self.call("take", id=q["id"], lots=lots, yes=yes, maxCost=limit * lots)
        q["remaining"][int(not yes)] -= lots
        # Illustrative cash-equivalent fees tracked in the demo ledger only.
        w = self.events[m["b"]][1] / 10000
        cost = f["cost"] / 1e6 * (1 - w if branch else w)
        fee = cost * 0.01
        m["fees"] += fee
        m["reward"] = m["fees"] * 0.2 * m["mi"]
        self.trades.append(
            dict(**f, market=name, branch=branch, uid=q["uid"], cash=cost, fee=fee)
        )

    def close(self):
        if self.report is not None:
            raise ValueError("Already closed")
        if self.evidence is None:
            self.evidence = self.call("close")
        inputs = dict(
            manifest=self.manifest,
            offers=self.offers,
            posted=self.posts,
            evidence=self.evidence,
        )
        report = validate(**inputs)
        self.receipts["report"] = self.cluster.confirm(inputs, report)
        self.call("release")
        self.report = report

    def resolve(self, results):
        if self.report is None:
            raise ValueError("Close round first")
        if set(results) != set(self.events):
            raise ValueError("Resolve every event")
        if self.results:
            raise ValueError("Already resolved")
        receipts = self.call("resolve", results=results)
        by_child = {r["child"]: r for r in receipts}
        for t in self.trades:
            receipt = by_child[t["child"]]
            t["payout"] = t["lots"] / 100 if receipt["payout"] else 0
            t["redeem"] = receipt["tx"]
        self.results = results

    def state(self):
        return dict(
            events=self.events,
            markets=self.markets,
            trades=self.trades,
            manifest=self.manifest,
            offers=self.offers,
            auction=self.result,
            report=self.report,
            results=self.results,
            receipts=self.receipts,
        )
