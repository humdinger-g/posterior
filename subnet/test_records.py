"""Recompute the evidence displayed in the walkthrough from signed inputs."""

import json
from unittest import TestCase
from .local import ROOT
from .audit import verify
from .entry import menu
from .discovery import SAMPLE
from .check_network import ratios_match


def read(name):
    return json.loads((ROOT / "demo" / (name + ".json")).read_text())


class Records(TestCase):
    def test_registered_rounds(self):
        benchmark = read("testnet")
        run = read("market-testnet")
        for d in (benchmark, run):
            m = d["manifest"]
            self.assertEqual(
                (m["network"], m["netuid"], m["validator_uids"]), ("test", 754, [0, 5])
            )
            self.assertEqual(m["validators"][0], m["owner"])
            self.assertEqual(m["validators"], benchmark["manifest"]["validators"])
            self.assertEqual(
                [x["hotkey"] for x in m["miners"].values()],
                [x["hotkey"] for x in benchmark["manifest"]["miners"].values()],
            )
            self.assertEqual(sum(verify(d)["weights"].values()), m["budget"])
        self.assertEqual(run["manifest"]["snapshot"], json.loads(SAMPLE.read_text()))
        src = run["manifest"]["source"]
        for plan, rate, actual in zip(
            src["plans"], (8, 11, 7, 13), src["menus"], strict=True
        ):
            self.assertEqual(menu(src["books"], plan, rate), actual)
        self.assertEqual(len(run["trades"]), 8)
        self.assertEqual(len(benchmark["trades"]), 2)
        for t in run["trades"]:
            q = next(x for x in run["posted"] if x["id"] == t["id"])
            self.assertEqual(
                t["cost"], t["lots"] * (q["ask"] if t["yes"] else 10000 - q["bid"])
            )
            self.assertEqual(t["payout"], 10 if t["yes"] and t["branch"] == 0 else 0)
        self.assertEqual(run["report"]["weights"], {"0": 71098, "1": 13475, "3": 15427})
        receipt = read("testnet.owner")
        self.assertEqual(receipt["weights"], benchmark["report"]["weights"])
        self.assertEqual(receipt["round"], benchmark["manifest"]["round"])
        self.assertTrue(receipt["success"])
        self.assertEqual(receipt["tx"], "8709949-0006")

    def test_landing(self):
        landing = (ROOT / "docs/index.html").read_text()
        for q in read("market-testnet")["posted"]:
            if q["parent"] // 256 == 4:
                for side in ("bid", "ask"):
                    self.assertIn(f"{q[side] / 100:.2f}%", landing)
        self.assertIn("subnet 754", landing)
        overview = (ROOT / "SUBMISSION.md").read_text()
        for filename in ("testnet.owner", "market-testnet.validator"):
            self.assertIn(read(filename)["tx"], overview)
        for asset in ("posterior.mp4", "markets.png"):
            self.assertEqual(
                (ROOT / "demo" / asset).read_bytes(),
                (ROOT / "docs" / asset).read_bytes(),
            )

    def test_observation(self):
        receipt = read("testnet.owner")
        o = read("testnet.observed")
        self.assertTrue(o["matches"] and ratios_match(receipt["weights"], o["weights"]))
        for key in ("netuid", "round", "tx", "uid", "reveal_round"):
            self.assertEqual(receipt[key], o[key])
        self.assertEqual(o["validator"], read("testnet")["manifest"]["owner"])
        self.assertGreaterEqual(o["last_update"], int(receipt["tx"].split("-")[0]))
        self.assertGreaterEqual(o["block"], o["last_update"])

    def test_both_transitions_and_epoch(self):
        epoch = read("epoch")
        self.assertEqual(epoch["block"], 8710491)
        self.assertEqual(epoch["rows"]["5"], [])
        self.assertEqual(epoch["rows"]["0"], read("testnet.observed")["weights"])
        for name, role in (("testnet", "owner"), ("market-testnet", "validator")):
            ledger = read(name)
            receipt = read(name + "." + role)
            row = read(name + ".observed")
            transition = read(name + ".transition")
            self.assertEqual(receipt["weights"], ledger["report"]["weights"])
            self.assertEqual(row["validator"], epoch["hotkeys"][receipt["uid"]])
            self.assertTrue(row["permits"][receipt["uid"]])
            self.assertTrue(
                row["matches"] and ratios_match(receipt["weights"], row["weights"])
            )
            self.assertEqual(
                dict(row["weights"]),
                {int(k): v for k, v in ledger["report"]["u16"].items()},
            )
            self.assertEqual(transition["weights"], row["weights"])
            self.assertEqual(transition["previous"], [])
            self.assertEqual(transition["previous_block"] + 1, transition["block"])
            self.assertEqual(transition["commit"], int(receipt["tx"].split("-")[0]))
            for artifact in (receipt, row, transition):
                self.assertEqual(artifact["round"], ledger["manifest"]["round"])
                self.assertEqual(artifact["netuid"], 754)
                self.assertEqual(artifact["uid"], receipt["uid"])
        self.assertLess(read("testnet.transition")["block"], epoch["LastEpochBlock"])
        self.assertEqual(
            read("market-testnet.transition")["previous_block"], epoch["block"]
        )
        for uid in range(1, 5):
            self.assertEqual(epoch["Emission"][uid] > 0, uid in (1, 3))
            self.assertEqual(epoch["Incentive"][uid] > 0, uid in (1, 3))


class Learning(TestCase):
    def test_learned_menu(self):
        from .learning import demonstration, summarize

        saved = read("learning")
        self.assertEqual(summarize(saved["records"]), saved["summary"])
        example = demonstration()
        honest = example["truth"]
        self.assertEqual(example["replay"], honest)
        self.assertEqual(honest["dealer_weight"], 28.607)
        learned = example["memoryless"]
        self.assertEqual(learned["dealer_weight"], 63.725)
        self.assertEqual(learned["net"], honest["net"])
        self.assertEqual(learned["gain_from_truth"], [0] * 4)
        self.assertEqual(
            {i: r[0] for i, r in honest["awards"].items()},
            {i: r[0] for i, r in learned["awards"].items()},
        )
