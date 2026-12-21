# Posterior · Bittensor Testnet 754

Posterior lets a trader buy the probability of one event conditional on another. Miners compete to keep both branches tradable. Validators check funded orders, reconstruct fills and compute each miner’s contribution by rerunning the auction without it.

[Walkthrough](demo/posterior.mp4) · [Run locally](README.md#local-demo) · [Pitch](PITCH.md) · [Economic evidence](EVIDENCE.md)

## Two signed rounds

| | Football benchmark | Polymarket pairs |
|---|---|---|
| Registered identities at Testnet block | 8,709,942 | 8,710,061 |
| Funding | Before selection | After selection |
| Miner UIDs | 1, 2, 3, 4 | 1, 2, 3, 4 |
| Validator signatures | UID 0 and UID 5 | UID 0 and UID 5 |
| Orders and fills | 8 orders, 2 fills | 4 orders, 8 fills |
| Target weights | UID 1 and 3 receive 20 each, UID 0 receives 60 | UID 1 receives 13.475, UID 3 receives 15.427, UID 0 receives 71.098 |
| Ledger | [Benchmark](demo/testnet.json) | [Assignment](demo/market-testnet.json) |

The owner, UID 0, submitted the benchmark weights in Testnet extrinsic **8709949-0006**. The [receipt](demo/testnet.owner.json) identifies the commitment block and reveal round. The row was empty at block 8,710,131 and [first appeared at 8,710,132](demo/testnet.transition.json). The [finalized observation](demo/testnet.observed.json) at block 8,710,358 contains the row 65,535 / 21,845 / 21,845 for UIDs 0 / 1 / 3. That is exactly 60% / 20% / 20%.

After receiving a validator permit, UID 5 submitted the Polymarket assignment in [extrinsic 8710423-0007](demo/market-testnet.validator.json). Its [weight row](demo/market-testnet.observed.json) first appeared at [block 8,710,492](demo/market-testnet.transition.json). The stored integers for UIDs 0 / 1 / 3 are 65,535 / 12,421 / 14,220, exactly the SDK output for that ledger.

The [epoch record](demo/epoch.json) was read at block 8,710,491, immediately before the second reveal. It shows a consensus vector of 39,320 / 13,106 / 13,106 for UIDs 0 / 1 / 3 and a positive emission entry of 29,520,164,766 in raw chain units for each winning miner. These entries reflect the first round. Validator submissions, consensus scores and emissions have different units.

Both rounds use registered Testnet hotkeys on one machine and a local Solidity exchange with simulated collateral.

## Review in two minutes

1. Open **Polymarket**. Inspect the source questions, public midpoints and four model instructions. Choose **Run with four miners** and keep funding after selection.
2. Open **Subnet**. The first miner offers to fund the GPU book for 9.760 units. Removing its entire menu reduces surplus from 60.992 to 57.277. It receives 13.475 if its orders pass verification.
3. Return to **Markets**, choose H200, and buy ten YES claims with B300 above $10.50. The 13.38% ask costs 1.338 shares of that condition. Close trading, inspect target weights, resolve all events YES, then check the ten-unit payout.
4. Replay the two saved ledgers offline. Compare both rounds to the public chain independently with the [operator commands](subnet/README.md#testnet-verification).

```sh
.venv/bin/python -B -m subnet.audit < demo/testnet.json
.venv/bin/python -B -m subnet.audit < demo/market-testnet.json
.venv/bin/python -B -m subnet.reexecute
```
