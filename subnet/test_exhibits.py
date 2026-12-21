from copy import deepcopy
from unittest import TestCase
from .audit import verify
from .experiments import coalition, fee_caps, suppliers
from .local import Local
from .reference import bounds, load
from .validator import validate


class Exhibits(TestCase):
    def test_bounds(self):
        self.assertEqual(bounds(0.083, 0.0605), (0, 1))
        self.assertAlmostEqual(bounds(0.8, 0.5)[0], 0.6)
        self.assertEqual(len(load()["markets"]), 5)
        with self.assertRaises(ValueError):
            bounds(0.5, 0)

    def test_renewal(self):
        self.assertEqual(
            fee_caps({"a": 0, "b": 105, "c": 400}, 2, 2, 100),
            {"a": 0, "b": 26, "c": 50},
        )
        with self.assertRaises(ValueError):
            fee_caps({"a": -1}, 1, 2, 100)

    def test_competition(self):
        self.assertEqual(coalition()["best"], 18)
        self.assertEqual(coalition(20)["profitable"], 0)
        self.assertEqual(coalition(22)["best"], 10)
        values = suppliers(100)
        self.assertGreaterEqual(values[8]["surplus"], values[1]["surplus"])

    def test_cluster(self):
        lab = Local()
        self.addCleanup(lab.stop)
        self.assertEqual(len(set(lab.cluster.keys)), 6)
        self.assertEqual(len({p.pid for p, _ in lab.cluster.nodes}), 6)
        lab.post(lab.add(1, 4), 5, None, 200)
        lab.buy("1-4", 1, False, 500, 7000)
        lab.close()
        bad = deepcopy(lab.evidence)
        bad[0]["ask"] += 1
        self.assertNotIn(
            1, validate(lab.manifest, lab.offers, lab.posts, bad)["weights"]
        )
        data = dict(**lab.state(), posted=lab.posts, evidence=lab.evidence)
        verify(data)
        for key in ["report", "auction"]:
            corrupted = deepcopy(data)
            corrupted["receipts"][key][0] = corrupted["receipts"][key][1]
            with self.assertRaises(ValueError):
                verify(corrupted)
        lab.resolve({i: False for i in range(1, 7)})
        self.assertEqual(lab.trades[0]["payout"], 5)
        old = lab.offers
        lab.reset()
        self.assertEqual(validate(lab.manifest, old, lab.posts).awards, {})
        lab.cluster.nodes[-1][0].terminate()
        lab.cluster.nodes[-1][0].wait(timeout=5)
        with self.assertRaises(ValueError):
            lab.close()
        self.assertIsNone(lab.report)


class Binding(TestCase):
    def test_signed_registry(self):
        import json
        from pathlib import Path
        from .testnet import prepare, publish
        from .nodes import attestation
        from .validator import canonical
        from bittensor_wallet import Keypair

        data = json.loads(
            (Path(__file__).resolve().parents[1] / "demo/round.json").read_text()
        )
        m = data["manifest"]
        with self.assertRaises(ValueError):
            prepare(None, 9001, data)
        keys = [
            Keypair.create_from_mnemonic(Keypair.generate_mnemonic()) for _ in range(2)
        ]
        m.update(
            network="test",
            netuid=9001,
            owner="mock-owner",
            block=33,
            validator_uids=[5, 6],
            validators=[k.ss58_address for k in keys],
        )
        for stage in ("auction", "report"):
            inputs = dict(manifest=m, offers=data["offers"], posted=data["posted"])
            if stage == "report":
                inputs["evidence"] = data["evidence"]
            msg = canonical(attestation(inputs, data[stage]))
            data["receipts"][stage] = [k.sign(msg).hex() for k in keys]
        by_uid = {
            0: "mock-owner",
            5: keys[0].ss58_address,
            6: keys[1].ss58_address,
            **{int(i): x["hotkey"] for i, x in m["miners"].items()},
        }

        class Registry:
            network = "test"
            endpoint = "wss://test.finney.opentensor.ai:443"
            finalized_block = 34

            def query(self, name, params, block):
                assert block == 34 and params[0] == 9001
                field = name[1]
                if field == "Keys":
                    return by_uid[params[1]]
                if field == "Uids":
                    return next(i for i, v in by_uid.items() if v == params[1])
                return dict(
                    SubnetOwnerHotkey="mock-owner", NetworksAdded=True, Tempo=360
                )[field]

        registry = Registry()
        result = prepare(registry, 9001, data)
        uids, raw = publish(registry, result)
        self.assertEqual(dict(zip(uids, raw)), {0: 65535, 1: 21845, 3: 21845})
        by_uid[1] = "replaced"
        with self.assertRaises(ValueError):
            prepare(registry, 9001, data)
