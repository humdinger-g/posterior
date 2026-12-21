# Liquidity procurement

Run from the workspace root with Python 3.10 or later. The local replay uses only the standard library.

```sh
python3 -B -m subnet
python3 -B -m subnet subnet/examples/round.json
python3 -B -m unittest -v subnet.test_procurement
python3 -B -m subnet.deviations
python3 -B -m subnet.valuation
```

The [fixture](examples/round.json) reproduces the [design example](../CONDITIONAL_MARKETS.md#miner-emissions). UID 1 and UID 3 each earn 20 of 100 units. UID 0 is the fixture’s reserved burn key. A live integration must resolve that key from the subnet.

## Scope of the replay

The caller supplies a frozen list of canonical market identifiers, integer public values and a slot limit. Each bid refers to a whole partition. The local model assumes that a registered UID has reserved separate collateral for every offer. Among equal surpluses, the market identifier and then the numeric UID break ties. Repeated offers by the same UID on the same market count once at the lowest ask.

The delivery list contains verified (UID, market) pairs for this round. In the prototype, missing any assigned market forfeits the UID’s entire award. For example, remove the entry for UID 3 to get weights 20 for UID 1 and 80 for the burn key. Replaying a fixture does not establish that the submitted events happened. Authentication, collateral checks, order execution, delivery verification and chain submission are outside this module.

## Checks

The unit tests compare the allocation and every winning UID’s counterfactual against exhaustive search in 250 generated rounds. The deviation grid compares 4,096 sets of reports from two aliases against truthful reporting under one UID in each of 100 scenarios. These tests assume complete delivery and independent costs.

Removing just a winning bid would let a miner manipulate its own replacement price. With one slot and three markets worth 50 each, a miner requests 12 on A and 14 on B. Another requests 30 on C. Removing only A would pay 14. Withdrawing B would raise that payment to 30. Removing the entire UID pays 30 either way.

Collusion remains possible. In the main example, Y can withdraw and increase X’s award from 20 to 30. They could share the gain.

## Market value experiment

The [snapshot](examples/gamma.json) contains five records from the [Polymarket Gamma markets API](https://docs.polymarket.com/api-reference/markets/list-markets). It preserves the source URL, timestamps, questions, IDs and 24-hour volume. The question labels refer to the events in that file. No contract compatibility or trading eligibility is inferred.

The experiment holds three synthetic subsidy requests fixed and varies only the public values. Both outcomes of the second event belong to each job. Under the volume rule, each pair gets a cap proportional to the lower of its two underlying volumes, scaled to a maximum of 50 and rounded down.

| Target given condition | Ask | Equal cap | Volume cap | Award with equal caps | Award with volume caps |
|---|---:|---:|---:|---:|---:|
| BTC given SOL | 18 | 50 | 50 | — | 25 |
| ETH given SOL | 14 | 50 | 39 | 18 | — |
| Cuban regime falls given US invasion | 10 | 50 | 38 | 18 | 13 |

The ranking changes even though the offers are identical across runs. Reversing target and condition leaves the volume score unchanged. A trader’s demand for those two directions can differ substantially. Treat volume as a comparison baseline only. To evaluate the ranking, compare the cost and availability of executing a fixed order in each direction during comparable periods with and without subsidies.

The snapshot is sufficient for offline replay. To attempt a fresh pull, run `python3 -B -m subnet.snapshot`. It prints JSON and exits with an error if any original question is missing from the current top 100.

## Signed auction modes

The standalone command above covers the early-funding rule. The full server also runs a capacity-one matching auction. In that mode each worker signs one menu containing the price, spread and subsidy request for each alternative. Depth is fixed by the round. The validators read the EVM at three stages. They confirm an empty book before the assignment, match the funded orders to the menus, then reconcile fills and remaining inventory at close. Both attestations are required at every stage.

[Assignment code](assignment.py) keeps the best matching for each occupied subset of at most three markets. One UID can serve one market. The payment is the winning request plus the reduction in surplus after removing the winner’s entire menu. Internally 100,000 ticks equal 100 weight units. A missing order receives zero and the residual goes to the owner. The [early-funding control](entry.py) permits dealers to revise entry decisions before posting and submitting zero requests.

The [saved discovery run](examples/discovery.json) contains the original responses, including fallible model explanations. Token IDs, dates and questions come from the exchange. A dealer averages its signed strength with the correlation of contemporaneous hourly price changes, in percentage points. This is a simulation input. The dealer scales the feasible gap from independence by that fraction and rounds both conditional midpoints to the nearest basis point. The weighted average returns the target midpoint to within half a basis point. A separate response field sets the half-spread. Public prices are never represented as exchange quotes on the conditional claims.

## Testnet verification

The following commands require the locked dependencies and access to the public Bittensor Testnet RPC. Neither uses a wallet.

```sh
.venv/bin/python -B -m subnet.testnet 754 --uids 1 2 3 4 5
.venv/bin/python -B -m subnet.check_network demo/testnet.json demo/testnet.owner.json
.venv/bin/python -B -m subnet.check_network demo/market-testnet.json demo/market-testnet.validator.json
.venv/bin/python -B -m subnet.history demo/testnet.json demo/testnet.owner.json demo/testnet.observed.json
.venv/bin/python -B -m subnet.history demo/market-testnet.json demo/market-testnet.validator.json demo/market-testnet.observed.json
.venv/bin/python -B -m subnet.epoch 754 8710491
```

The checker verifies the ledger and participant bindings, reads the commitment and success events at the specified extrinsic index, and compares the signer's finalized weight row with the submitted proportions. Live queries use the current registry and row. Later changes can supersede them. Older event queries require a node retaining historical state. The history command searches the interval from the commitment through the saved observation, then checks two consecutive blocks on either side of the change. It assumes an initially empty row and one commitment in the interval.

## Operator run

The local runner uses a dedicated test wallet with hotkeys named owner, miner1 through miner4, and validator, registered at UIDs 0 through 5 in that order. The owner and validator sign the round. Only a permitted signer can submit. Use a new ledger filename for each new round. An existing filename loads the recorded ledger for validation.

```sh
.venv/bin/python -B -m subnet.network_round 754 /tmp/assignment.json --wallet posterior-testnet --discovery subnet/examples/discovery.json
```

Omit --discovery for the fixed benchmark. The command above does not submit weights. Adding --submit owner or --submit validator signs and sends a Testnet transaction with the designated hotkey. The adapter checks the finalized registry, validator permit and age of the signed round before submission. It refuses mainnet. Each submitted transaction gets a separate receipt. Use --wait 5400 on the checker to poll for a reveal. Do not retry a submission while its commitment is awaiting reveal.
