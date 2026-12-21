"""Independently read the local BranchBook through a read-only loopback RPC."""

import httpx

# keccak256 event signatures and selector from contracts/BranchBook.sol.
POSTED = "0x14145524bf7edc778b9dd007099d7580318f656746b2e211c447e76ea33053ba"
FILLED = "0xdebcba0c417984933a8947ba330ceccdfb82cbc4ace9fd09733e5f85ddf842e9"
QUOTES = "0xa61cf0d4"


def words(data):
    if not data.startswith("0x") or (len(data) - 2) % 64:
        raise ValueError("invalid ABI data")
    return [int(data[i : i + 64], 16) for i in range(2, len(data), 64)]


def check_chain(port, manifest, posted, evidence=None, selection=False, **_):
    """Compare every event and final inventory at the pre-release block."""
    with httpx.Client(
        base_url=f"http://127.0.0.1:{int(port)}", trust_env=False, timeout=8
    ) as client:

        def rpc(method, *params):
            return (
                client.post("/", json=dict(method=method, params=params))
                .raise_for_status()
                .json()["result"]
            )

        book = manifest["book"]
        tip = rpc("eth_blockNumber")
        stop = (
            tip if selection or evidence is not None else hex(manifest["cutoff_block"])
        )

        def events(topic):
            return rpc(
                "eth_getLogs",
                dict(address=book, fromBlock="0x0", toBlock=stop, topics=[topic]),
            )

        posts = events(POSTED)
        if len(posts) != len(posted):
            raise ValueError("missing order")
        used = {}
        for log, q in zip(posts, posted, strict=True):
            _, idx, maker, round_id = log["topics"]
            target, parent, bid, ask, lots, expiry = words(log["data"])
            expected = (
                int(idx, 16),
                int(maker, 16),
                round_id,
                target,
                parent,
                bid,
                ask,
                lots,
                expiry,
                log["transactionHash"],
                int(log["blockNumber"], 16),
            )
            observed = (
                q["id"],
                int(q["maker"], 16),
                q["round"],
                int(q["target"], 16) << 8,
                q["parent"],
                q["bid"],
                q["ask"],
                q["lots"],
                q["expiry"],
                q["tx"],
                q["block"],
            )
            if observed != expected:
                raise ValueError("order differs from EVM log")
            used[q["id"]] = [0, 0]
        if evidence is None:
            return
        for log in events(FILLED):
            side, lots, cost = words(log["data"])
            idx = int(log["topics"][1], 16)
            used[idx][1 - side] += lots
        end = int(rpc("eth_getBlockByNumber", stop, False)["timestamp"], 16)
        for q, record in zip(posted, evidence, strict=True):
            data = QUOTES + format(q["id"], "064x")
            state = words(rpc("eth_call", dict(to=book, data=data), stop))
            opened = int(
                rpc("eth_getBlockByNumber", hex(q["block"]), False)["timestamp"], 16
            )
            if record != dict(
                q, opened=opened, end=end, left=state[5:7], used=used[q["id"]]
            ):
                raise ValueError("delivery differs from EVM logs or inventory")
