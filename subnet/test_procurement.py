from itertools import product
from random import Random
import unittest
from .procurement import Bid, clear, settle


class ProcurementTests(unittest.TestCase):
    def test_round(self):
        bids = [Bid(1, "A", 12), Bid(2, "A", 20), Bid(3, "B", 14), Bid(4, "C", 10)]
        values = dict(A=50, B=40, C=30)
        r = clear(values, bids, 2, 100)
        self.assertEqual(r.surplus, 64)
        self.assertEqual(settle(r, {(1, "A"), (3, "B")}, 0), {1: 20, 3: 20, 0: 60})
        self.assertEqual(settle(r, {(1, "A"), (2, "B")}, 0), {1: 20, 0: 80})
        self.assertEqual(r, clear(values, reversed(bids), 2, 100))
        self.assertEqual(
            r, clear(values, bids + [Bid(1, str(i), 1) for i in range(1000)], 2, 100)
        )

    def test_entire_bidder_excluded(self):
        v = dict.fromkeys("ABC", 50)
        bids = [Bid(1, "A", 12), Bid(1, "B", 14), Bid(2, "C", 30)]
        self.assertEqual(clear(v, bids, 1, 50).awards[1].payment, 30)
        r = clear(v, bids, 2, 100)
        self.assertEqual(r.awards[1].payment, 80)
        self.assertEqual(settle(r, {(1, "A")}, 0), {0: 100})

    def test_ties_and_duplicates(self):
        bids = [Bid(2, "A", 4), Bid(1, "A", 3), Bid(1, "A", 3), Bid(3, "A", 4)]
        self.assertEqual(clear({"A": 10}, bids, 1, 10).awards[1].payment, 4)
        self.assertEqual(clear({"A": 10}, bids[::3], 1, 10).awards[2].payment, 4)

    def test_invalid_inputs(self):
        for v in (11, -1, 0.3, True):
            with self.assertRaises(ValueError):
                clear({"A": v}, [], 1, 10)
        with self.assertRaises(ValueError):
            clear({"A": 10}, [Bid(1, "A", -1)], 1, 10)
        with self.assertRaises(ValueError):
            settle(clear({"A": 10}, [Bid(0, "A", 1)], 1, 10), set(), 0)
        self.assertEqual(settle(clear({}, [], 1, 10), set(), 0), {0: 10})

    def test_against_exhaustive_search(self):
        rng = Random(99)
        for _ in range(250):
            v = {m: rng.randint(1, 10) for m in "ABC"}
            bids = [
                Bid(rng.randrange(4), rng.choice("ABC"), rng.randrange(11))
                for _ in range(8)
            ]
            k = rng.randint(1, 3)

            def optimum(exclude=None):
                rows = [
                    [0]
                    + [v[m] - b.ask for b in bids if b.market == m and b.uid != exclude]
                    for m in v
                ]
                return max(
                    sum(xs) for xs in product(*rows) if sum(x != 0 for x in xs) <= k
                )

            r = clear(v, bids, k, 10 * k)
            self.assertEqual(r.surplus, optimum())
            for uid, a in r.awards.items():
                self.assertEqual(a.alternative, optimum(uid))
                self.assertLessEqual(a.ask, a.payment)
                self.assertLessEqual(a.payment, sum(v[m] for m in a.markets))


if __name__ == "__main__":
    unittest.main()
