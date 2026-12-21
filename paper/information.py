"""Finite-state checks for Information and Incentives in Conditional Prediction Markets.

Run python3 -m paper.information. The comparisons are deterministic and
check the identities, not an empirical sample of traders or forecasts.
"""

from math import isclose, log, log1p
from random import Random


def check(x, y):
    if not isclose(x, y, abs_tol=1e-11, rel_tol=1e-10):
        raise AssertionError((x, y))


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def bern(p, event):
    return p if event else 1 - p


def kl(p, q):
    return p * log(p / q) + (1 - p) * log((1 - p) / (1 - q))


def release(b, q, revisions, channel):
    """Enumerate (signal, branch, public release, target) with fair signal."""
    log_gain = square_gain = variance = remainder = 0.0
    for likelihood in channel:
        prob = dot(b, likelihood)
        w = [mass * obs / prob for mass, obs in zip(b, likelihood)]
        base = dot(w, q)
        for private in revisions:
            updated = dot(w, private)
            change = [p - prior for p, prior in zip(private, q)]
            variance += prob * dot([x - y for x, y in zip(w, b)], change) ** 2 / 2
            for i, p in enumerate(private):
                if w[i] == 0:
                    continue  # This branch is ruled out by the release.
                for outcome in (0, 1):
                    mass = prob * w[i] * bern(p, outcome) / 2
                    ratio = bern(updated, outcome) / bern(base, outcome)
                    log_gain += mass * log(ratio)
                    square_gain += mass * ((outcome - base)**2 - (outcome - updated)**2)
                    # Posterior branch probabilities with and without S given X,Z.
                    informed = w[i] * bern(p, outcome) / bern(updated, outcome)
                    public = w[i] * bern(q[i], outcome) / bern(base, outcome)
                    remainder += mass * log(informed / public)
    check(square_gain, variance)
    return log_gain, remainder


def check_signal(rng, k):
    masses = [rng.uniform(.2, 1) for _ in range(k)]
    b = [v / sum(masses) for v in masses]
    q = [rng.uniform(.15, .85) for _ in b]
    a = dot(b, q)
    raw = [rng.uniform(-.06, .06) for _ in b]
    delta = [v - dot(b, raw) for v in raw]
    revisions = [[p + sign * d for p, d in zip(q, delta)] for sign in (-1, 1)]
    growth = 0.0
    for private in revisions:
        check(dot(b, private), a)
        for i, p in enumerate(private):
            for outcome in (0, 1):
                wealth = bern(p, outcome) / bern(q[i], outcome)
                growth += b[i] * bern(p, outcome) * log(wealth) / 2
    check(growth, sum(dot(b, [kl(p, x) for p, x in zip(v, q)]) for v in revisions) / 2)
    news = [rng.uniform(.05, .95) for _ in b]
    gains = []
    for signal in ([.5] * k, [.25 + .5 * v for v in news], news):
        gain, remainder = release(b, q, revisions, [signal, [1 - x for x in signal]])
        check(gain + remainder, growth)
        gains.append(gain)
    check(gains[0], 0)
    if not -1e-11 <= gains[1] <= gains[2] + 1e-11 <= growth + 2e-11:
        raise AssertionError(gains)

    # A release that reveals the branch with probability t.
    t = rng.random()
    channel = [[1 - t] * k] + [[t * (i == j) for i in range(k)] for j in range(k)]
    gain, remainder = release(b, q, revisions, channel)
    check(gain, t * growth)
    check(remainder, (1 - t) * growth)

    h0 = [rng.random() for _ in b]
    d = [rng.uniform(-1, 1) for _ in b]
    # The least-cost static cover occurs at a breakpoint of the convex objective.
    cost, target = min(
        (dot(b, [h + max(v - x, 0) for h, v in zip(h0, d)]) + a * x, x)
        for x in d
    )
    exact = dot(b, [h + v * p for h, v, p in zip(h0, d, q)])
    check(cost - exact, dot(b, [
        (1 - p) * max(v - target, 0) + p * max(target - v, 0)
        for v, p in zip(d, q)
    ]))


def check_spread(rng):
    lo, hi = sorted((rng.uniform(.02, .98), rng.uniform(.02, .98)))
    p = rng.uniform(.01, .99)
    for depth in (100, rng.uniform(.01, 3)):
        best = 0
        for prob, price in ((p, hi), (1 - p, 1 - lo)):
            quantity = min(depth, max(0, (prob - price) / (price * (1 - price))))

            def utility(x):
                return prob * log1p((1 - price) * x) + (1 - prob) * log1p(-price * x)

            # Independently maximize the trading objective with a bounded search.
            left, right = 0, min(depth, 1 / price)
            for _ in range(90):
                x, y = (2 * left + right) / 3, (left + 2 * right) / 3
                if utility(x) < utility(y):
                    left = x
                else:
                    right = y
            check(utility(quantity), utility((left + right) / 2))
            best = max(best, utility(quantity))
        if depth == 100:
            check(best, kl(p, min(hi, max(lo, p))))



def check_revision(rng):
    b,w=rng.uniform(.01,.99),rng.random()
    x,y=rng.uniform(.05,.95),rng.uniform(.05,.95)
    a=b*x+(1-b)*y
    l1,u1=x*rng.random(),x+(1-x)*rng.random()
    l2,u2=y*rng.random(),y+(1-y)*rng.random()
    lo=max((l1-a)/(1-b),(a-u2)/b)
    hi=min((u1-a)/(1-b),(a-l2)/b)
    assert lo-1e-12<=x-y<=hi+1e-12
    endpoints=[]
    for d in (lo,hi):
        p,q=a+(1-b)*d,a-b*d
        assert l1-1e-12<=p<=u1+1e-12 and l2-1e-12<=q<=u2+1e-12
        z=w*p+(1-w)*q
        check(z,a+(w-b)*d)
        endpoints.append(z)
    center=sum(endpoints)/2
    for m in endpoints:
        expected=m*(1-center)**2+(1-m)*center**2
        check(expected-m*(1-m),((w-b)*(hi-lo)/2)**2)


if __name__ == "__main__":
    rng = Random(260612)
    for branches in range(2, 10):
        for _ in range(250):
            check_signal(rng, branches)
            check_spread(rng)
    for _ in range(2000):
        check_revision(rng)
    print("2,000 revision intervals, 2,000 signal and hedge models, 4,000 spread/depth cases passed")
