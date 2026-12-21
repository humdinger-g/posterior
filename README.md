# posterior

Two traders can agree that Argentina has a 49% chance of winning and that Messi has a 60% chance of starting. One puts Argentina at 65% with Messi and 25% without him. The other says 75% and 10%. Both forecasts average to 49%. Neither of the two ordinary markets gives them a reason to trade with one another.

Posterior lets them trade the difference before the lineup comes out. The first trader can sell a claim for 0.66 shares of “Messi starts.” The second can buy it. Each claim pays one unit if Messi starts and Argentina wins. A winning goal from the bench pays zero.

The exchange pairs existing Polymarket questions. A Bittensor subnet procures the liquidity that makes both scenarios tradable. Miners quote the cost of serving a market. Validators compare alternative suppliers, check collateral and fills, and assign weight for delivered service.

[Walkthrough](demo/posterior.mp4) · [Testnet evidence](SUBMISSION.md) · [Market design](CONDITIONAL_MARKETS.md) · [Experiments](EVIDENCE.md) · [Pitch](PITCH.md)

![Conditional quotes and order ticket](demo/markets.png)

## Local demo

Install Node.js 22, npm and uv, then run the following command from the project root.

```sh
./run-local.sh
```

Open the [exchange](http://127.0.0.1:8729) or the [interactive examples and papers](http://127.0.0.1:8729/research/). First launch installs the locked dependencies and compiles Solidity. Set POSTERIOR_PORT to choose another port. The app binds to loopback. Starting a new round replaces the shared session. The bundled snapshots, recorded model responses and locally generated signing keys let you run both experiments without a wallet, account or paid API calls.

**Trade the final.** Choose the 0.66 YES quote if Messi starts. Ten claims cost 6.6 parent shares, equivalent to 3.96 before the illustrative 1% fee. Open **Subnet** to inspect four funded bids. Close trading, resolve the first two events YES and redeem ten units. In a new round, change UID 2’s request from 20 to 13 under **Edit bids**. UID 1 keeps the award but its replacement cost falls.

**Run the Polymarket auction.** Open **Polymarket → Run with four miners**. Choose when dealers fund orders. With funding after selection, four signed menus compete for two places. In the archived run UID 1 quotes GPU rental prices and UID 3 quotes political risk. Open **Subnet** to see how much surplus each dealer adds. Both sides of the cryptocurrency book remain empty. Switch to funding before selection to see how the same miners choose where to commit capital when losing orders stay executable.

**Inspect the records.** After closing trading, save the ledger before resetting. Both validators must have signed the same allocation and delivery result. The later-funding rule also requires signatures on the assignment before deposits.

```sh
curl -fsS http://127.0.0.1:8729/api/audit > round.json
.venv/bin/python -B -m subnet.audit < round.json
```

## From Polymarket to Testnet

Two validators submitted separate weight rows on **Bittensor Testnet 754**. Both rows were revealed. The [network state at block 8,710,491](demo/epoch.json) shows positive incentive and emission entries for the two miners selected in the football round. The Polymarket row appeared one block later.

| Stage | Record |
|---|---|
| Discovery | [Public markets and model responses](subnet/examples/discovery.json) from 21 December 2026. A sector filter narrowed 36 candidates to ten. GPT-4.1 mini proposed six pairs and supplied four separate dealer plans. |
| Execution | [Signed assignment](demo/market-testnet.json) with four registered miner hotkeys, two validator signatures per stage, four funded orders and eight local fills. Validator UID 5 [submitted the resulting weights](demo/market-testnet.validator.json) in Testnet extrinsic 8710423-0007. The [revealed row](demo/market-testnet.observed.json) matches every encoded weight. |
| Weight submission | [Benchmark ledger](demo/testnet.json) and [owner receipt](demo/testnet.owner.json) for subnet 754, extrinsic 8709949-0006. The [finalized row](demo/testnet.observed.json) matches 60/20/20. This is the football benchmark with configured requests. Its weights are separate from the assignment above. |
| Simulation | [15,000 simulated rounds across three policies](demo/entry.json) with 5,000 matched draws per policy. The baseline also checks all 24 dealer orders on each draw. |

The browser reads public prices and never submits orders to Polymarket. **Refresh prices** fetches fresh books and hourly histories for the saved tokens while retaining the original model plans and volume caps. An expired or unverifiable book leaves the snapshot unchanged. To discover new markets after expiry, run the following commands. Only the first uses paid inference. It prompts for an OpenRouter key if OPENROUTER_API_KEY is unset.

```sh
.venv/bin/python -B -m subnet.discovery --out /tmp/posterior-fresh.json
POSTERIOR_DISCOVERY=/tmp/posterior-fresh.json POSTERIOR_PORT=8731 ./run-local.sh
```

[Discovery](subnet/discovery.py) reads public Gamma markets, CLOB books and Data API price history. It restricts the model to supplied IDs and checks event identity, deadlines and common sector. An inference run makes at most seven requests, each capped at 650 output tokens, and stops if reported cost exceeds $0.04. A partial response or too few eligible pairs can end the run. The separate football listing form can also use an installed local Ollama model named qwen3.5:2b.

## Execution and verification

[BranchBook](contracts/BranchBook.sol) locks inventory on an in-memory EVM. The [test ledger](contracts/MockV2.sol) issues parent shares and resolves binary outcomes manually. The contracts use six decimal places and a lot is 0.01 claim. The ticket fills against a single quote. Fees and creator rewards are accounting entries. No private exchange endpoints, Polygon transactions or real funds are involved.

[Four miner processes and two validator processes](subnet/nodes.py) run on one host. Each validator [reads the EVM](subnet/chainproof.py) through a read-only RPC, parses order and fill logs and checks remaining inventory before release. Both trust the same EVM. [Offline replay](subnet/audit.py) authenticates their signed inputs and outputs through close. Manual outcomes and the subsequent redemption display fall outside the signed allocation. Network participation and the local execution environment are documented in [the operator guide](subnet/README.md).

## Learning to bid

Two losing miners can make the winners expensive to replace without earning anything themselves. In one learned equilibrium the same two books cost 63.725 weight units instead of 28.607. Run the command below to retrain the four miners and test each unilateral deviation to truthful bidding.

```sh
.venv/bin/python -B -m subnet.learning --case
```

The [full experiment](EVIDENCE.md#learning-to-bid) compares 960 training runs. Letting a miner replay the auction with alternative bids brought average payments closer to the truthful benchmark. The effect was strongest when miners did not condition their next bid on who won.

## Research

[Information and Incentives in Conditional Prediction Markets](docs/posterior.pdf) studies when research about the link between events earns a trading return and how it improves forecasts as information arrives. It also derives the cost of hedging a joint loss. [Source](paper/posterior.tex)

[Liquidity Procurement in Posterior](docs/procurement.pdf) studies how the timing of the deposit changes participation, which bids identify funding costs and how much capital it takes to serve rare scenarios. [Source](paper/procurement.tex)

```sh
python3 -B -m paper.information
.venv/bin/python -B -m paper.replay
python3 -B -m paper.coverage
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error posterior.tex procurement.tex)
```

## Reproduction

Run `.venv/bin/python -B -m subnet.reexecute` to deploy fresh contracts and repeat all ten fills in the signed rounds. It compares assignments, orders, inventory, redemption amounts and target weights while allowing local addresses and transaction hashes to change.

Run `./scripts/check.sh` with Google Chrome installed. It starts an isolated server on port 18729, runs Python and Solidity tests, replays the ledgers, checks the papers’ calculations and exercises the browser. Override POSTERIOR_CHECK_PORT if occupied. Ganache can fall back to JavaScript on Node 22. Run `python3 scripts/package.py` to validate local document links and build an allowlisted ZIP and checksum under dist. To record a new walkthrough, use Chrome and FFmpeg with `node scripts/record.mjs` against a fresh server. The recorder replaces the local video.
