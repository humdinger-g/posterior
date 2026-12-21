# posterior

**Track 1 · Build a Subnet**

An election desk can buy a claim on a party victory and another on a nomination. It still cannot read the party’s chances under each nominee from those two prices. A [Polymarket example](EVIDENCE.md) shows how large the gap can be. Two actively traded parent contracts admit the full 0–100% range for the conditional probability.

posterior puts the scenarios next to each other with executable YES and NO quotes. Traders pay in shares of the condition. [Seer](https://seer-3.gitbook.io/seer-documentation/getting-started/navigate-our-site/conditional-markets) already demonstrates that settlement model. Our contribution is a way to buy coverage for every branch and measure the cost of replacing a market maker.

## Why Bittensor

A liquidity provider can be good at one market and expensive in another. Miners bid market by market. Validators can check the same inventory and fills and submit their own weights. On subnet 754, validators reconstruct funded orders and fills from the exchange. Removing each winner’s bids reveals how much service the other miners could supply. Across [5,000 matched cost draws](EVIDENCE.md), asking miners for binding offers before they fund the orders raised mean service value net of funding costs from 39.31 to 50.90. Mean weight allocated to dealers fell from 78.69 to 51.08. The network gives competing suppliers a common record against which to check those decisions.

## First customers

Start with election forecasting desks that already publish nominee scenarios. Offer their analysts a comparison view with price, size and settlement exposure. Reach them through election dashboard authors and forecasting newsletters. Ask each participant for a pair of existing contracts, the size they would trade and the price at which they would return.

The proposed first pilot covers three pairs and ten desks over four weeks. Alternate funded and unfunded windows within each pair. Record the share of minutes with 100 executable claims on both sides of both branches, cost for a ten-claim order, returning desks and subsidy per incremental hour of coverage. Keep a pair only if coverage improves and at least two independent desks return in separate weeks. These are pilot targets. No customer adoption is claimed.

## Revenue and rollout

Charge a transaction fee and share it with market creators. At the demo’s fee settings, covering 100 cash units of daily operating cost requires about 10,235 in daily turnover. Test willingness to pay for historical quotes separately. Reduce the reserve as organic liquidity appears.

The [Testnet run](SUBMISSION.md) used subnet 754 with four miners and two signing validators on one host. The next pilot would separate custody across operators. Before accepting real collateral, validate settlement against the intended position contracts, review market access and resolution rules, and commission a contract audit. Expand beyond binary conditions only after the pilot shows enough demand to support additional books.
