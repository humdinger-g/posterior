# Conditional prediction markets on Bittensor

**2026 Bittensor Global Hackathon · Track 1 — Build a Subnet**

A trader wants to know how likely a party is to win an election if a particular candidate becomes its nominee. The nomination market gives the price of the candidate winning the nomination. The election market gives the price of the party winning the election. Neither price tells the trader what the party’s chances are with that candidate.

Our market lets the trader quote and trade that conditional probability. The scanner pairs existing Polymarket events using public order books and price history. The exchange executes local trades on those pairs and includes a separate football benchmark. Bittensor miners supply liquidity for the conditional trades.

## What users trade

The creator selects a binary target event $A$ and a partition $B_1,\ldots,B_K$ of the possible outcomes. Exactly one branch must occur. In the election example, $A$ is a party victory and each $B_i$ identifies the nominee. The nomination market needs an “other” outcome if the named candidates do not exhaust the field. For a binary condition, the two branches are $B$ and $\neg B$.

Each branch quotes $P(A\mid B_i)$. A trader can take either side of the question “Will the party win given this nominee?” The underlying events retain their original resolution criteria. The user does not need to discover or price a separate intersection market.

## How a conditional trade settles

The unit of account for branch $i$ is **one YES share of $B_i$**. A YES price of 0.60 means the buyer pays 0.60 of that share. At the same matched price, the NO buyer contributes the remaining 0.40. Their combined payment backs both claims in full.

| Outcome | YES buyer receives | NO buyer receives |
|---|---:|---:|
| $B_i$ occurs and $A$ occurs | 1 | 0 |
| $B_i$ occurs and $A$ fails | 0 | 1 |
| A different branch occurs | 0 | 0 |

Payouts are in units of the underlying settlement asset, assuming binary resolution. If the condition fails, the collateral itself expires worthless. **There is no cash refund.** A trader buying in with cash bears exposure to the probability of the condition as well as the conditional outcome.

### Why use the condition as collateral?

Let $b$ be the cash price of YES on $B$, $q$ the conditional YES quote, and $p$ the trader’s estimate of $P(A\mid B)$. First assume the trader agrees with the market about $B$, so their estimate of $P(B)$ is $b$. Ignore fees, spreads and financing costs.

| Per YES claim | Cash stake refunded if $B$ fails | YES on $B$ as collateral |
|---|---:|---:|
| Cash needed at entry | $q$ | $bq$ |
| Expected payout including any refund | $bp+(1-b)q$ | $bp$ |
| Expected profit | $b(p-q)$ | $b(p-q)$ |
| Expected return on entry cost | $b(p-q)/q$ | $(p-q)/q$ |

For $0<b<1$ and $q>0$, using branch collateral multiplies the expected return on entry cost by $1/b$. It does so by reducing the cash needed to open the position. Expected profit per claim stays the same under the stated assumption.

Suppose nomination shares cost 10 cents, the conditional YES quote is 0.50, and the trader estimates a 70% chance of victory given nomination. Buying 100 conditional YES claims costs 50 nomination shares, worth **\$5**.

| Election outcome | Profit with a cash refund | Profit with nomination shares |
|---|---:|---:|
| Candidate nominated, party wins | +\$50 | +\$95 |
| Candidate nominated, party loses | −\$50 | −\$5 |
| Candidate not nominated | \$0 | −\$5 |
| **Expected profit** | **\$2** | **\$2** |
| **Expected return on entry cost** | **4%** | **40%** |

The two trades carry different risks. If the trader assigns the nomination probability $r$ instead of $b$, expected profit with nomination shares becomes $rp-bq$. The difference from the refund contract is $q(r-b)$. A trader can be right about the candidate’s electoral strength and still overpay for nomination shares.

### Polymarket V2 settlement path

For compatible markets, the [Polymarket V2 router](https://github.com/Polymarket/polymarket-v2-external/blob/main/docs/router.md) and [combinatorial module](https://github.com/Polymarket/polymarket-v2-external/blob/main/src/modules/CombinatorialModule.sol) expose the following operations.

1. **Wrap.** Call `wrap` on YES($B_i$) to obtain a single-leg combinatorial position.
2. **Split.** Call `splitOnCondition` with that position and the condition ID of $A$. Each parent share produces one claim on $B_i \cap A$ and one on $B_i \cap \neg A$.
3. **Merge.** A holder of equal quantities of both claims can call `mergeOnCondition` to recover the wrapped parent position. Calling `unwrap` restores the original branch shares.
4. **Redeem.** A holder who keeps a claim through resolution can call `redeem` once its payout is determined.

This path was checked against the published contracts. The demo executes the trade on a local EVM with a simulated V2 ledger. No Polygon transaction was submitted. The payout examples assume unambiguous YES or NO outcomes. [Polymarket also supports split payouts](https://docs.polymarket.com/concepts/positions-tokens).

## Market creation and discovery

Anyone can propose and create a conditional market. The team can publish the first markets while the user base is small. Creators can use an LLM to search existing listings for related questions and identify partitions traders may care about.

The discovery problem grows quickly. A catalog of 1,000 binary events permits 999,000 ordered pairs before accounting for duplicates or logically equivalent questions. Listing every pair would spread market makers’ capital across many questions with little demand. The purpose of search is to help people choose which relationships to bring to market.

[Polymarket](https://help.polymarket.com/en/articles/13364541-how-are-markets-created) and [Kalshi](https://help.kalshi.com/en/articles/13823833-suggesting-a-new-market) accept suggestions for new underlying events and have teams that decide which to list. Here, creators combine events that already have settlement rules. [Seer](https://seer-3.gitbook.io/seer-documentation/getting-started/navigate-our-site/conditional-markets) already supports user-created conditional markets backed by parent outcome tokens. Our implementation pairs the underlying questions and uses a Bittensor subnet for market making. The test ledger models the positions locally.

## Creator rewards

Creators earn a share of the trading fees their markets generate. That share increases with the mutual information between the target and the partition, estimated from prices after trading begins.

Balanced branches alone tell us little. Consider two possible partitions, each with two equally likely branches and the same implied 50% chance of $A$.

| Conditional YES prices | Implied mutual information |
|---|---:|
| 51% and 49% | 0.00029 bits |
| 90% and 10% | 0.531 bits |

Learning the branch barely changes the first forecast. In the second market it shifts the forecast by 40 percentage points in either direction.

Let $w_i$ be the price of branch $B_i$ normalized across the partition, $q_i$ the conditional YES price in that branch, and $\bar q=\sum_i w_i q_i$. The price-implied mutual information in bits is

$$
I(A;B)=H_2(\bar q)-\sum_i w_i H_2(q_i),
\qquad H_2(x)=-x\log_2 x-(1-x)\log_2(1-x).
$$

Using the weighted average $\bar q$ keeps the calculation internally consistent even if the standalone market for $A$ quotes a different price. If all branches quote the same probability, mutual information is zero.

Prices measure what traders currently believe. A logically obvious relationship can score highly, and a thin market can be cheap to move. Tying the reward to collected fees means a market with no trades pays its creator nothing. The fee percentage and the method for sampling prices remain open.

## Roles in the subnet

| Participant | Activity | Economic incentive |
|---|---|---|
| Trader | Buys or sells conditional claims | Trading profit or loss |
| Market creator | Selects the target and partition | Share of fees linked to price-implied mutual information |
| Miner | Posts collateralized bids and asks and bears inventory risk | Trading spread and miner emissions |
| Validator | Measures the liquidity miners provide and submits weights to Bittensor | Validator dividends under [Yuma Consensus](https://www.bittensor.com/docs/internals/consensus) |

Traders already have a financial incentive to price events accurately. The subnet rewards the separate service of making it possible for others to trade.

## Miner emissions

The timing of a deposit determines what the bid means. The exchange supports two rules. Both use a 100-unit weight budget, two slots and a cap of 50 per market. Each service consists of a bid and ask on both outcomes of a binary condition.

### Funding after selection

In the Polymarket run, a miner can finance one market. It signs a menu of alternatives before depositing. Validators choose the matching with the highest sum of market values less requests. If miner $i$ wins market $m$, the transfer is $d_{im}+F-F_{-i}$, where $F$ denotes the winning surplus and $F_{-i}$ is the best matching without that miner. Removing it can change several assignments. Validators sign the assignment before deposits, then check the selected terms against the funded quotes and fills. Missing delivery sends the corresponding weight to the owner key. No replacement is paid in that round.

Here the request covers the cost of funding an order. Truthful reporting is weakly dominant for a dealer committed to deliver, with one feasible assignment at a time and utility linear in transfers. The [implementation](subnet/assignment.py) uses thousandths of a weight unit. The [signed ledger](demo/market-testnet.json) contains all four menus and both validator signatures at each stage.

### Funding before selection

We use a reverse Vickrey–Clarke–Groves (VCG) auction to procure liquidity. Listing a market is free of any requirement to win a subsidy. Each auction selects which markets receive support and which miner must supply liquidity on each selected market. Other traders and market makers can still quote there.

Before bids open, validators need a common list of eligible markets and a public value $v_m$ for each. The value is the maximum share of the round’s miner budget worth spending on that market. It applies to the whole partition. The football benchmark fixes these values. The Polymarket experiment scales the geometric mean of the parents’ 24-hour volumes to a maximum of 50. This proxy measures turnover in the parent markets.

Each bid $b_{im}$ is a request for weight on market $m$ after miner $i$ has funded both sides of every branch. The miner must be able to honor every order simultaneously, including orders on markets where it receives no award.

### Selection and payment

Write the round’s miner budget as $H$ integer weight units. For at most $k$ awards, cap each $v_m$ at $H/k$. Keep the lowest bid below each market’s cap. Award up to $k$ markets in descending order of surplus $v_m-b_{im}$. Let $W$ be the sum of the winning surpluses.

For each winning miner, remove **all** its bids, including losing bids, and solve the same allocation problem again. Call the resulting surplus $W_{-i}$. For the set $M_i$ of markets won by that miner, its payment on delivery is

$$
p_i=\sum_{m\in M_i}b_{im}+W-W_{-i}.
$$

With $H=100$ and $k=2$, consider these offers.

| Market | Public value | Bids | Best surplus |
|---|---:|---|---:|
| A | 50 | X asks 12, Y asks 20 | 38 |
| B | 40 | Z asks 14 | 26 |
| C | 30 | U asks 10 | 20 |

X and Z win with total surplus 64. Without X, Y replaces it and surplus falls to 56. X earns 12 + 64 − 56 = 20. Without Z, market C takes the second slot and surplus falls to 58. Z earns 14 + 64 − 58 = 20.

Validators assign the remaining 60 units to the [owner burn or recycle key](https://www.bittensor.com/docs/concepts/emission-weights). Renormalizing just the two payments would give each miner half the budget and undo the auction pricing. The amounts are target weights. Actual payouts depend on [validator weight submission](https://www.bittensor.com/docs/guides/validating) and Yuma Consensus.

### Incentives

A miner’s payment cannot exceed the sum of the public values of its awards. Removing that miner still leaves every other winning bid feasible. The lost surplus therefore cannot exceed that miner’s own winning surplus. The cap per market keeps total payments within budget.

For a fixed set of funded orders, the truthful bid is the incremental cost of winning. This assumes independent funding, additive costs, full delivery and utility linear in weight units. In the demo even losing orders stay firm. If winning imposes no extra obligation, bidding zero is weakly dominant. A zero request can still earn a positive payment if removing the miner reduces the best available surplus. The [technical supplement](docs/procurement.pdf) derives the separate decision to enter. Its payoff equals the selected surplus evaluated at its true costs minus the best alternative without it. Its bids cannot change that alternative. This argument concerns subsidy requests only. It does not establish that quotes are accurate or prevent miners from colluding.

[Local demo](README.md) · [Auction experiments](subnet/README.md)
