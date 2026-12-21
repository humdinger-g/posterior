import json
import unittest
from copy import deepcopy
from .audit import verify
from .local import Local, EVENTS, information
from .testnet import inspect, publish
from .validator import validate


class Workflow(unittest.TestCase):
    def test_round(self):
        lab = Local()
        self.addCleanup(lab.stop)
        self.assertAlmostEqual(information(5000, [9000, 1000]), 0.5310044064)
        self.assertEqual(information(5000, [5000, 5000]), 0)
        with self.assertRaises(ValueError):
            lab.buy("1-2", 0, True, 1000, 6599)
        for side in [True, False]:
            lab.buy("1-2", 0, side, 1000, 7000)
            lab.buy("1-2", 1, side, 1000, 8000)
        lab.buy("1-2", 0, True, 250, 6600)
        lab.close()
        self.assertEqual(lab.report["weights"], {0: 60, 1: 20, 3: 20})
        with self.assertRaises(ValueError):
            lab.buy("1-2", 0, True, 1000, 6600)
        data = json.loads(
            json.dumps({**lab.state(), "posted": lab.posts, "evidence": lab.evidence})
        )
        verify(data)
        corrupted = deepcopy(lab.evidence)
        corrupted[0]["left"][0] -= 1
        self.assertEqual(
            validate(lab.manifest, lab.offers, lab.posts, corrupted)["weights"],
            {0: 80, 3: 20},
        )
        data["offers"][1]["data"]["ask"] = 49
        with self.assertRaises(ValueError):
            verify(data)
        lab.resolve({i: True for i in EVENTS})
        self.assertEqual([x["payout"] for x in lab.trades], [10, 0, 0, 0, 2.5])
        with self.assertRaises(ValueError):
            lab.resolve({i: True for i in EVENTS})

        # Fresh signatures for the zero-request benchmark in the paper.
        lab.reset([0, 0, 0, 0])
        lab.close()
        self.assertEqual(lab.report["weights"], {0: 90, 3: 10})
        verify({**lab.state(), "posted": lab.posts, "evidence": lab.evidence})


class Client:
    endpoint = "wss://test.finney.opentensor.ai:443"
    network = "test"
    finalized_block = 55

    def query(self, name, params, block):
        assert block == 55
        table = {
            "NetworksAdded": True,
            "SubnetOwnerHotkey": "owner",
            "Tempo": 20,
            "Keys": {32: "owner", 4: "worker"},
            "Uids": {"owner": 32, "worker": 4},
        }
        val = table[name[1]]
        return val[params[1]] if len(params) > 1 else val


class Chain(unittest.TestCase):
    def test_dry(self):
        client = Client()
        r = dict(inspect(client, 2, [4]), weights={32: 60, 4: 40}, network="test")
        self.assertEqual(publish(client, r), ([32, 4], [65535, 43690]))
        for changes in [
            dict(owner="bad"),
            dict(block=1),
            dict(hotkeys={4: "other"}),
            dict(network="finney"),
        ]:
            with self.assertRaises(ValueError):
                publish(client, r | changes)
