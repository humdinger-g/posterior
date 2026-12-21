# What posterior measures

## A missing market price

On 21 December 2026 the [BTC market](https://gamma-api.polymarket.com/markets/701503) quoted 0.082 / 0.084 for a dip to $35,000 by year-end. The [SOL market](https://gamma-api.polymarket.com/markets/7494930) quoted 0.056 / 0.065 for a dip to $40 in December. Their reported 24-hour volumes were 82,394 and 49,406, rounded. [Saved responses](subnet/examples/parents.json) contain the source timestamps and condition IDs. The five requests were sequential.

Treating those midpoints as probabilities gives 8.3% and 6.05%. Every SOL dip could coincide with a BTC dip. Equally, the events could be disjoint. Both models reproduce both midpoints. A trader asking about BTC given SOL still faces the entire 0–100% range.

For marginals $a$ and $0<b<1$, the intersection is at least $\max(0,a+b-1)$ and at most $\min(a,b)$. Divide by $b$ for the conditional bounds. The [reader](subnet/reference.py) applies that calculation to the [Gamma API](https://docs.polymarket.com/api-reference/markets/get-market-by-id). Parent volume measures trading on the underlying questions. The pilot has to measure demand for the conditional trade separately.

## Funding before and after selection

The [signed Polymarket run](demo/market-testnet.json) records six underlying questions and three proposed markets. Each dealer can afford one market. The public values are 50 for Iranian political risk, 31 for GPU rentals and 28 for cryptocurrency drawdowns. They come from relative parent volumes. All four model responses favored the cryptocurrency pair, but supplying it contributed less to the objective than either of the other two books.

| Miner | Political risk | GPU rentals | Crypto | Assignment | Target weight |
|---|---:|---:|---:|---|---:|
| 1 | 11.712 | 9.760 | 7.808 | GPU rentals | 13.475 |
| 2 | 16.170 | 13.475 | 10.780 | — | 0 |
| 3 | 10.248 | 8.540 | 6.832 | Political risk | 15.427 |
| 4 | 19.032 | 15.860 | 12.688 | — | 0 |

Miner 3 is the cheapest supplier of both funded books. Assigning it to political risk saves 1.464 relative to miner 1. Assigning it to GPU rentals saves only 1.220. If miner 3 disappears, miner 1 switches to political risk and miner 2 takes GPU rentals. The validator must recompute the matching to price that substitution.

[Simulation code](subnet/simulation.py) and [results](demo/entry.json) use seed 754. Each of 5,000 draws gives four dealers independent rates uniform on [1,38]. A dealer’s cost is its rate times collateral divided by 100, multiplied by 1, 1.25 or 1.5 in order of its stated preference. Each rule sees the same rates. Prices and model responses stay fixed. In the first rule a dealer revises its proposed entry until nobody can improve by switching, funds its chosen book, then requests zero. In the second it reports each funding cost before selection and commits to deliver one assignment.

| Policy | Deposit | Both slots filled | Mean dealer weight | Mean value less funding cost |
|---|---|---:|---:|---:|
| Recorded plans | Before | 97.78% | 78.692 | 39.307 |
| Recorded plans | After | 95.04% | 51.078 | 50.896 |
| Common plan | Before | 96.48% | 79.909 | 45.456 |
| Common plan | After | 93.54% | 44.802 | 55.576 |
| Double cost | Before | 52.30% | 60.357 | 27.996 |
| Double cost | After | 45.96% | 49.936 | 31.206 |

Early funding under a random order attained the exact optimum in 18.42% of the baseline draws and 77.23% of aggregate attainable net value. Checking all 24 orders for each draw produced a best fixed order worth 39.343 on average. Selecting an order separately with knowledge of each draw matched the optimum in every case. The signed-menu rule obtains that matching directly from reported costs under full delivery. The [procurement paper](docs/procurement.pdf) proves the result and explains why higher net value can coexist with fewer funded books.

The common plan ranks by public value and uses a 100-basis-point half-spread. Changing ranks changes the assumed costs, so the comparison cannot measure forecasting skill. The runs measure incentives conditional on supplied preferences. Only the two signed ledgers use registered hotkeys. The Monte Carlo runs call the same allocation routines without broadcasting transactions or buying additional inference.

## Learning to bid

In one simulation the same two dealers supplied the same two markets at the same cost, yet their combined weight rose from 28.607 to 63.725. The two losing miners had learned to ask for three times their costs. Their offers made the winners look expensive to replace. Neither loser could earn a positive return by undercutting a winner.

Run `.venv/bin/python -B -m subnet.learning --case` to retrain these four agents. This is the largest stable excess payment at unchanged optimal net value among the memoryless runs, seed 9190. The columns show the payments to the winning dealers. The four entries in each bid vector are percentages of each miner’s simulated funding cost in UID order.

| Reports | Bid vector | Political risk, UID 1 | GPU rentals, UID 3 | Total |
|---|---|---:|---:|---:|
| At cost | 100, 100, 100, 100 | 15.166 | 13.441 | 28.607 |
| Learned from own payoff | 125, 300, 100, 300 | 32.725 | 31.000 | 63.725 |
| Learned with auction replay | 100, 100, 100, 100 | 15.166 | 13.441 | 28.607 |

For each miner, replacing its learned menu with its true costs while fixing the other three menus changes its profit by zero. Under binding delivery the pivot rule makes truthful reporting a best response against any fixed rival bids. It follows that even an unrestricted unilateral change in the menu cannot improve on this outcome in the single auction. The distinction between a weakly dominant report and a unique equilibrium matters for the budget.

### Feedback from losing bids

A miner observes little about its alternatives when it repeatedly loses. Once the auction closes it can use the published bids to compute the payoff it would have earned at each alternative request. The [experiment](subnet/learning.py) compares independent learners receiving only their realized profit with learners that also perform this calculation. No miner receives another dealer’s true cost. This is an offline experiment with full delivery and fixed costs within a training run.

| Training rule | Mean dealer weight | Mean net value | Runs above truthful weight | Mean best deviation gain |
|---|---:|---:|---:|---:|
| Truthful reference | 33.742 | 57.910 | 0 | 0 |
| Q-learning, no memory | 40.409 | 57.490 | 142 | 0.405 |
| Same, with replay | 33.739 | 57.910 | 0 | 0 |
| Q-learning, previous winners observed | 39.276 | 56.854 | 143 | 1.263 |
| Same, with replay | 34.410 | 57.813 | 67 | 0.079 |
| Expected SARSA, previous winners observed | 40.233 | 57.046 | 150 | 1.126 |

Each learned row contains 192 runs. With no memory, 69 runs without replay exceeded the truthful payment and allowed no profitable unilateral deviation. With replay none did. Giving the agents the previous winners as a signal changed the comparison. Replay reduced mean payments in 22 of 24 cost settings, but 67 individual runs still exceeded the truthful reference. The effect depends on what the dealers learn from previous auctions. Publishing menus permits this feedback but cannot compel its use.

### Reproduction of the learning experiment

```sh
.venv/bin/python -B -m subnet.learning
.venv/bin/python -B -m subnet.learning --full | cmp - demo/learning.json
```

The [record](demo/learning.json) contains all 960 frozen policies, rates, seeds and deviation gains. The 24 cost vectors use independent rates drawn uniformly from 5 to 18 and rounded to three decimals. The four plans and the three markets are fixed to the Polymarket snapshot. For each vector, eight training seeds are shared across the five learning rules. Each run starts with zero Q-values and lasts 20,000 simultaneous decisions. The program precomputes the 1,296 possible joint action profiles for each cost vector using the same matching and payment code as the signed auction.

A miner scales its three costs by 75, 100, 125, 150, 200 or 300 percent and observes payment less true funding cost. Its exploration probability declines linearly from 0.41 towards 0.01 and its learning rate from 0.18 towards 0.02. Training breaks ties randomly. Evaluation takes the first maximizing action and starts with no previous winners. The discount factor is 0.95. The history-dependent replay update uses the winners that would have resulted from each alternative bid.

For evaluation we freeze three rivals and optimize the fourth miner’s discounted profit over the six actions in every reachable state, then repeat for each miner. We report the largest gain per run, averaged across runs. Discounted values are multiplied by 0.05. Both policy evaluation and value iteration run for 500 steps, leaving a discounted tail below 0.000001 weight units. We count gains of at most 0.00001 as zero. For agents with memory, this test covers only the specified action space and initial state. The training runs share cost vectors and should not be treated as independent observations of live traders.

## Competition with multiple awards per dealer

Run `.venv/bin/python -B -m subnet.experiments` from the project root. [Code](subnet/experiments.py) and [recorded output](demo/experiments.json) accompany this report. Each row uses the same 2,000 rounds, seeded with 27. Six markets each have a value of 50. Two slots share a 100-unit budget. This comparison assumes a cost incurred only on winning, unlike the funded benchmark. Each supplier independently draws a cost from 10 through 65 per market, uniformly, bids cost, has sufficient collateral and delivers. Each larger pool keeps the earlier suppliers.

| Suppliers | Mean markets awarded | Mean target payment | Mean value less supplier cost |
|---:|---:|---:|---:|
| 1 | 1.992 | 99.6000 | 56.9570 |
| 2 | 2 | 53.7005 | 67.7425 |
| 4 | 2 | 34.3645 | 74.0850 |
| 8 | 2 | 26.4895 | 77.4515 |

A single contracted supplier faces no substitute, so its payment reaches the reserve on every award. With four suppliers, the mean payment falls by 65.5%. A central auctioneer with the same bidders and rule would get the same numbers. The case for Bittensor depends on attracting independent balance sheets and giving validators a way to challenge the operator’s account of delivery. The experiment isolates competition. It cannot establish that Bittensor recruits those suppliers more cheaply.

An observed run cleared 100,000 bids on 1,000 markets with 20 winners in a median 24.71 ms across five trials. Only the Python allocation and payment calculation was timed. Signature checks, EVM calls, transport and consensus are excluded. The code sorts bids within each market, keeps two distinct UIDs and repeats allocation once per winning UID. Verification and capital requirements remain proportional to submitted coverage.

## How a losing maker can raise the winner’s payment

Open **Subnet → Edit bids**. Change UID 2 from 20 to 30. UID 1 still wins at a cost of 12. Its payment rises from 20 to 30 because UID 2 was its cheapest replacement. The coalition can split the extra 10. The next best allocation now includes market C. Raising UID 2’s request again cannot increase this payment.

We held the other two makers fixed and enumerated all 51 × 51 integer requests from the coalition. Profit equals awards less the true costs of winning services. The optional fifth supplier posts a separate, funded offer on market A in the model. The table excludes any fee for keeping that offer available.

| Independent replacement ask | Best coalition profit | Reports beating truthful profit of 8 |
|---:|---:|---:|
| None | 18 | 1,564 |
| 30 | 18 | 1,564 |
| 25 | 13 | 770 |
| 22 | 10 | 689 |
| 20 | 8 | 0 |

At 22, the independent quote saves at most 8 units per attacked round. If this particular attack happens with probability $p$ and honest rounds are unchanged, paying more than $8p$ per round for standby coverage loses money. Another UID controlled by the coalition offers no such protection. These are sensitivity tests. The default live demo uses the original four bidders.

The [alias test](subnet/deviations.py) checks 409,600 reports for one supplier splitting its own bids. The coalition above controls an actual substitute with its own costs. The two tests ask different questions.

## Renewal and maker economics

The demo fixes reserves before bidding. A separate [candidate renewal rule](subnet/experiments.py) makes a completed market earn its next cap from realized fees. Let $F_m$ be the prior window’s collected fees after rebates, creator payments and refunds, and $U$ a conservative upper bound on the cash value of one weight unit. Set

$$v_m=\min(\lfloor H/k\rfloor,\lfloor F_m/(2U)\rfloor).$$

Each fee receipt must be attributed to exactly one market and one renewal. A new market can trade with a zero cap. Any initial subsidy requires an explicit pilot budget. Under the assumed bound, generating an extra 100 in net fees can buy at most 50 in added subsidy capacity, before rounding. This argument covers a whole market’s funded capacity. A participant can still exploit other users’ fees, rounding thresholds, or a stale conversion rate. The demo has simulated fees and no exchange-rate oracle, so it does not use this rule to pay miners.

For 100 claims per side and a 2-point spread, one maker locks 98 shares of each branch. If the two parent prices sum to one, that costs 98 cash units. If exactly 100 YES and 100 NO claims fill in the same branch, the maker retains both complementary claims and earns two branch shares before costs. A single-sided fill leaves directional risk. At a 60% condition price, two branch shares are worth 1.20 before resolution. A maker should compare expected spread income plus realized subsidy against adverse selection, capital costs, execution fees and gas.

At a 1% trading fee and 0.11476 bits of mutual information, the example creator share is 2.2952% of fees. Covering 100 in daily expenses from retained fees requires roughly 10,235 of daily cash-equivalent volume, before other rebates. This is a break-even calculation with illustrative inputs.

## What the validator can establish

Four miner processes sign menus in the assignment run and post fixed spreads in the football benchmark. Two validator processes independently query the same chain, sign the inputs and calculated result, and must agree before the operator displays verified weights. The replay rejects a changed signature, a changed posted quote or a mismatched report. The test suite also stops one validator and verifies that no report is issued.

Both validators use the same code and trust the local EVM worker. A compromised source could mislead both. The signatures cover the auction and delivery evidence through close. They do not authenticate the manual outcome choices or trader-facing settlement history. Losing makers also post firm quotes in the football benchmark. Observed availability therefore cannot be attributed to the subsidy. A pilot must compare funded and unfunded periods without requiring losing bidders to keep inventory locked for the whole window.
