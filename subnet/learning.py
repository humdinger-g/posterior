"""Independent tabular Q-learning in the repeated capacity-one auction."""

import argparse
from itertools import product
import json
from random import Random
from statistics import mean
from concurrent.futures import ProcessPoolExecutor
from .assignment import match, requests, SCALE
from .entry import setup, menu
from .discovery import SAMPLE

MULTIPLIERS = (75, 100, 125, 150, 200, 300)
ACTIONS = range(len(MULTIPLIERS))
TRUTH = (1,) * 4
N = range(4)
DISCOUNT = 0.95


def reports(costs, actions):
    return {
        i + 1: {
            m: (v * MULTIPLIERS[actions[i]] + 50) // 100 for m, v in costs[i].items()
        }
        for i in N
    }


def auction(values, costs, actions):
    outcome = match(values, reports(costs, actions))
    rewards = [0.0] * 4
    paid = net = mask = 0
    for uid, award in outcome.awards.items():
        name = award.markets[0]
        cost = costs[uid - 1][name]
        rewards[uid - 1] = (award.payment - cost) / SCALE
        paid += award.payment
        net += values[name] - cost
        mask |= 1 << (uid - 1)
    return mask, tuple(rewards), paid / SCALE, net / SCALE


def table(data, rates=(8, 11, 7, 13)):
    _, source = setup(data)
    books = source["books"]
    values = {m: t["value"] * SCALE for m, t in books.items()}
    costs = [
        requests(menu(books, p, r)) for p, r in zip(source["plans"], rates, strict=True)
    ]
    return {a: auction(values, costs, a) for a in product(ACTIONS, repeat=4)}


def train(game, seed, steps, gamma, mode="q"):
    # The only public state is the set of previous winners. Each dealer sees
    # its own realized utility. Values, actions and random streams are private.
    agents = [Random(4 * seed + i) for i in N]
    q = [[[0.0] * len(ACTIONS) for _ in range(16)] for _ in N]
    state = 0
    for t in range(steps):
        frac = t / steps
        epsilon = 0.4 * (1 - frac) + 0.01
        alpha = 0.16 * (1 - frac) + 0.02
        actions = []
        for i, rng in enumerate(agents):
            row = q[i][state]
            if rng.random() < epsilon:
                actions.append(rng.randrange(len(ACTIONS)))
            else:
                high = max(row)
                actions.append(rng.choice([a for a in ACTIONS if row[a] == high]))
        nxt, rewards, _, _ = game[tuple(actions)]
        if mode in ("memoryless", "replay"):
            nxt = 0
        for i, a in enumerate(actions):
            row = q[i][state]
            future = q[i][nxt]
            if mode in ("counterfactual", "replay"):
                # All rival reports are public after the auction. Reprice each own alternative.
                targets = []
                for j in ACTIONS:
                    trial = tuple(actions[:i] + [j] + actions[i + 1 :])
                    hypothetical, reward, _, _ = game[trial]
                    continuation = q[i][hypothetical if mode == "counterfactual" else 0]
                    targets.append(reward[i] + gamma * max(continuation))
                for j, target in enumerate(targets):
                    row[j] += alpha * (target - row[j])
            else:
                target = max(future)
                if mode == "expected_sarsa":
                    target = (1 - epsilon) * target + epsilon * sum(future) / len(
                        ACTIONS
                    )
                row[a] += alpha * (rewards[i] + gamma * target - row[a])
        state = nxt
    return {
        s: tuple(
            max(
                ACTIONS,
                key=lambda a: q[i][0 if mode in ("memoryless", "replay") else s][a],
            )
            for i in N
        )
        for s in range(16)
        if s.bit_count() <= 2
    }


def evaluate(game, policy):
    # Greedy evaluation without exploration. For fixed rivals each dealer
    # faces a finite discounted MDP. Compare with its optimal adaptive response.
    s = 0
    paid = net = 0
    returns = [0.0] * 4
    factor = 1 - DISCOUNT
    for _ in range(500):
        s, reward, w, v = game[policy[s]]
        paid += factor * w
        net += factor * v
        for i in N:
            returns[i] += factor * reward[i]
        factor *= DISCOUNT
    gaps = []
    for i in N:
        edges = {}
        for state, profile in policy.items():
            edges[state] = []
            for a in ACTIONS:
                nxt, rewards, _, _ = game[profile[:i] + (a,) + profile[i + 1 :]]
                edges[state].append((nxt, rewards[i]))
        values = dict.fromkeys(policy, 0.0)
        for _ in range(500):
            values = {
                s: max(r + DISCOUNT * values[n] for n, r in row)
                for s, row in edges.items()
            }
        gaps.append(round((1 - DISCOUNT) * values[0] - returns[i], 6))
    return dict(
        paid=round(paid, 6),
        net=round(net, 6),
        utilities=[round(x, 6) for x in returns],
        deviations=gaps,
    )


MODES = ("memoryless", "replay", "q", "counterfactual", "expected_sarsa")


def panel(job):
    idx, rates, seeds, steps = job
    game = table(json.loads(SAMPLE.read_text()), rates)
    outcomes = {}
    for mode in MODES:
        rows = []
        for seed in range(seeds):
            run_seed = 9000 + idx * seeds + seed
            policy = train(game, run_seed, steps, DISCOUNT, mode)
            score = evaluate(game, policy)
            if mode in ("memoryless", "replay"):
                if len(set(policy.values())) != 1:
                    raise ValueError("state leaked into memoryless run")
                a = policy[0]
                for i in N:
                    truth = game[a[:i] + (1,) + a[i + 1 :]][1][i]
                    if (
                        abs(truth - score["utilities"][i] - score["deviations"][i])
                        > 1e-5
                    ):
                        raise ValueError("best response differs from truthful menu")
            rows.append(dict(seed=run_seed, policy=policy, **score))
        outcomes[mode] = rows
    return dict(rates=rates, truth=game[TRUTH][2:], outcomes=outcomes)


def summarize(records):
    out = {
        "truth": dict(
            paid=mean(r["truth"][0] for r in records),
            net=mean(r["truth"][1] for r in records),
        )
    }
    for mode in MODES:
        rows = [(r["truth"][0], p) for r in records for p in r["outcomes"][mode]]
        stable = [(pay, p) for pay, p in rows if max(p["deviations"]) <= 1e-5]
        out[mode] = dict(
            runs=len(rows),
            stable=len(stable),
            stable_higher=sum(p["paid"] > pay + 1e-5 for pay, p in stable),
            mean_gain=round(mean(max(p["deviations"]) for _, p in rows), 6),
            paid=round(mean(p["paid"] for _, p in rows), 6),
            net=round(mean(p["net"] for _, p in rows), 6),
        )
    return out


def run(count=24, seeds=8, steps=20000, workers=4):
    if min(count, seeds, steps, workers) < 1:
        raise ValueError("positive sizes required")
    rng = Random(692837)
    jobs = [
        (i, tuple(round(rng.uniform(5, 18), 3) for _ in N), seeds, steps)
        for i in range(count)
    ]
    with ProcessPoolExecutor(workers) as pool:
        records = list(pool.map(panel, jobs))
    return dict(
        steps=steps,
        discount=DISCOUNT,
        multipliers=MULTIPLIERS,
        summary=summarize(records),
        records=records,
    )


def demonstration():
    """Re-train the largest stable excess payment at unchanged optimal net value."""
    data = json.loads(SAMPLE.read_text())
    rates = (5.519, 11.675, 7.070, 11.017)
    game = table(data, rates)
    _, source = setup(data)
    books = source["books"]
    values = {m: t["value"] * SCALE for m, t in books.items()}
    costs = [
        requests(menu(books, p, r)) for p, r in zip(source["plans"], rates, strict=True)
    ]
    examples = {}
    for mode in ("truth", "memoryless", "replay"):
        a = TRUTH if mode == "truth" else train(game, 9190, 20000, DISCOUNT, mode)[0]
        asks = reports(costs, a)
        result = match(values, asks)
        _, gains, payment, net = game[a]
        examples[mode] = dict(
            multipliers=[MULTIPLIERS[i] for i in a],
            awards={
                k: [award.markets[0], award.payment / SCALE]
                for k, award in result.awards.items()
            },
            dealer_weight=payment,
            net=net,
            gain_from_truth=[
                round(game[a[:i] + (1,) + a[i + 1 :]][1][i] - gains[i], 6) for i in N
            ],
        )
    return examples


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers", type=int, default=4)
    cli.add_argument(
        "--full",
        action="store_true",
        help="include every frozen policy and deviation test",
    )
    cli.add_argument(
        "--case",
        action="store_true",
        help="retrain seed 9190 under both feedback rules",
    )
    args = cli.parse_args()
    if args.case:
        print(json.dumps(demonstration(), indent=2))
        raise SystemExit
    output = run(workers=args.workers)
    print(
        json.dumps(
            output if args.full else output["summary"], indent=None if args.full else 2
        )
    )
