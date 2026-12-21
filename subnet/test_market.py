import copy
from decimal import Decimal
import itertools
import json
from pathlib import Path
from random import Random
from unittest import TestCase
from unittest.mock import patch
import httpx
from .assignment import match
from .audit import verify
from .check_network import ratios_match
from .discovery import SAMPLE, branches, refresh, quote, Router, Plan
from .entry import setup
from .local import Local
from .public_books import levels, fill
from .validator import validate
from .simulation import run


class Inputs(TestCase):
    def test_book(self):
        rows = [
            dict(price="0.11", size="2"),
            dict(price="0.1", size="10"),
            dict(price="0.11", size="2"),
        ]
        book = levels(rows)
        self.assertEqual(book[1][1], Decimal(4))
        self.assertEqual(fill(book, 12)["cash"], 1.22)
        self.assertEqual(fill(book, 18)["unfilled"], 4)
        with self.assertRaises(ValueError):
            levels([dict(price="NaN", size="1")])
        with httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json={"asset_id": "other"})
            )
        ) as client:
            with self.assertRaisesRegex(ValueError, "identity"):
                quote(client, {"token": "abc"})

    def test_refresh(self):
        sample = json.loads(SAMPLE.read_text())
        old = copy.deepcopy(sample)

        def new(client, market):
            return dict(market, bid=0.19, ask=0.21, history=[])

        with (
            patch("subnet.discovery.quote", new),
            patch("subnet.discovery.datetime") as dt,
        ):
            from datetime import datetime, timezone

            dt.now.return_value = datetime(2026, 12, 21, tzinfo=timezone.utc)
            dt.fromisoformat.side_effect = datetime.fromisoformat
            out = refresh(sample)
        self.assertEqual(sample, old)
        self.assertEqual(out["plans"], old["plans"])
        self.assertTrue(all(x["b"] == 2000 for x in out["pairs"]))
        self.assertNotEqual(setup(sample)[1]["digest"], setup(out)[1]["digest"])

    def test_llm(self):
        plan = dict(rank=[2, 1, 0], width=125, strength=[-5, 10, 5], reason="fixture")
        r = Router("dummy")
        payload = dict(
            usage=dict(prompt_tokens=20, completion_tokens=25, cost=0.0001),
            choices=[dict(message=dict(content=json.dumps(plan)))],
        )
        with patch(
            "httpx.Client.post", return_value=httpx.Response(200, json=payload)
        ) as post:
            self.assertEqual(r.decide("test", {}, Plan).model_dump(), plan)
            self.assertTrue(
                post.call_args.kwargs["json"]["response_format"]["json_schema"][
                    "strict"
                ]
            )
            r.calls = 7
            with self.assertRaises(ValueError):
                r.decide("test", {}, Plan)
            self.assertEqual(post.call_count, 1)

    def test_coherence(self):
        for a, b, s in itertools.product(
            (1, 563, 4567, 9000, 9999), (1, 1000, 5101, 9999), range(-100, 101)
        ):
            x, y = branches(a, b, s)
            self.assertTrue(0 <= min(x, y) <= max(x, y) <= 10000)
            self.assertLessEqual(abs(x * b + y * (10000 - b) - a * 10000), 5000)

    def test_scaled(self):
        self.assertTrue(
            ratios_match({0: 60, 1: 20, 3: 20}, [[1, 13107], [3, 13107], [0, 39321]])
        )
        for row in (
            [],
            [[0, 65535]],
            [[0, 9], [1, 3], [3, 3]],
            [[0, 39321], [1, 13107], [1, 13107]],
        ):
            self.assertFalse(ratios_match({0: 60, 1: 20, 3: 20}, row))

    def test_replay(self):
        saved = json.loads((Path(__file__).parents[1] / "demo/entry.json").read_text())
        self.assertEqual(run(json.loads(SAMPLE.read_text())), saved)


class Assignment(TestCase):
    def test_against_enumeration(self):
        rng = Random(754)
        for _ in range(250):
            caps = dict(a=rng.randrange(51), b=rng.randrange(51), c=rng.randrange(51))
            asks = {i: {m: rng.randrange(55) for m in caps} for i in range(1, 5)}

            def solve(ignore):
                return max(
                    sum(caps[m] - asks[i][m] for i, m in chosen)
                    for n in range(3)
                    for chosen in itertools.combinations(
                        [(i, m) for i in asks if i != ignore for m in caps], n
                    )
                    if len({i for i, m in chosen}) == len({m for i, m in chosen}) == n
                )

            result = match(caps, asks, budget=100)
            self.assertEqual(result.surplus, solve(None))
            for uid, award in result.awards.items():
                self.assertEqual(award.alternative, solve(uid))
                self.assertEqual(award.payment - award.ask, result.surplus - solve(uid))

    def test_strategic_reports(self):
        values = dict(a=4, b=3)
        rows = [dict(a=a, b=b) for a, b in itertools.product(range(5), repeat=2)]
        for rival in rows:
            outcomes = [
                match(values, {1: row, 2: rival}, budget=8).awards.get(1)
                for row in rows
            ]
            for costs, truth in zip(rows, outcomes):

                def utility(award):
                    return award.payment - costs[award.markets[0]] if award else 0

                self.assertEqual(utility(truth), max(map(utility, outcomes)))

    def test_signed_execution(self):
        sample = json.loads(SAMPLE.read_text())
        lab = Local(discovery=sample)
        self.addCleanup(lab.stop)
        self.assertEqual(lab.manifest["source"]["profile"], ["3-4", None, "1-2", None])
        lab.buy("1-2", 0, True, 1000, 9999)
        bad = copy.deepcopy(lab.posts)
        bad[0]["ask"] += 1
        for worker in (4, 5):
            with self.assertRaises(ValueError):
                lab.cluster.call(
                    worker,
                    rpc_port=lab.cluster.rpc_port,
                    manifest=lab.manifest,
                    offers=lab.offers,
                    posted=bad,
                )
        lab.close()
        ledger = dict(**lab.state(), posted=lab.posts, evidence=lab.evidence)
        self.assertEqual(verify(ledger)["weights"], {0: 71098, 1: 13475, 3: 15427})
        fake = copy.deepcopy(lab.manifest)
        fake["source"]["menus"][1]["3-4"]["cost"] += 1
        with self.assertRaises(ValueError):
            validate(fake, lab.offers, lab.posts)
        fake = copy.deepcopy(lab.manifest)
        fake["snapshot"]["pairs"][0]["demand"] += 1
        with self.assertRaises(ValueError):
            validate(fake, lab.offers, lab.posts)
        lab.reset(discovery=sample, unavailable=[3])
        lab.close()
        self.assertEqual(lab.report["weights"], {1: 13475, 0: 86525})
        verify(dict(**lab.state(), posted=lab.posts, evidence=lab.evidence))
        lab.reset(discovery=sample, assignment=False)
        lab.close()
        self.assertEqual(lab.report["weights"], {0: 19, 1: 50, 2: 31})
        lab.reset(discovery=sample, rates=[100] * 4)
        lab.close()
        self.assertEqual(lab.report["weights"], {0: 100000})
