"""Loopback-only miner and validator workers. Each process loads only its own signing identity."""

import hashlib
import os
from .entry import menu, respond
import json
import secrets
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import httpx
from bittensor_wallet import Keypair
from .chainproof import check_chain
from .validator import canonical, sign, validate, sheet
from .assignment import requests


def child_env():
    return {
        k: v
        for k, v in os.environ.items()
        if k
        in {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "VIRTUAL_ENV", "SYSTEMROOT"}
    }


def attestation(inputs, output):
    return dict(
        domain="posterior/local/v1",
        round=inputs["manifest"]["round"],
        input=hashlib.sha256(canonical(inputs)).hexdigest(),
        output=hashlib.sha256(canonical(output)).hexdigest(),
    )


def check_votes(keys, inputs, output, votes):
    if len(set(keys)) != 2 or len(votes) != 2:
        raise ValueError("two distinct local validators required")
    msg = canonical(attestation(inputs, output))
    for key, vote in zip(keys, votes):
        if not Keypair(ss58_address=key).verify(msg, bytes.fromhex(vote)):
            raise ValueError("validator disagreement or invalid receipt")


class Worker:
    def __init__(self, uid, wallet=None, role=None):
        self.uid = uid
        if wallet:
            from bittensor_wallet import Wallet

            self.key = Wallet(name=wallet, hotkey=role).hotkey
        else:
            self.key = Keypair.create_from_mnemonic(Keypair.generate_mnemonic())
        self.plan = None
        self.session = None

    def handle(self, request):
        if self.uid == 0:
            port = request.pop("rpc_port")
            check_chain(port, **request)
            report = validate(**request)
            if request.get("evidence") is None:
                report = asdict(report)
            return self.key.sign(canonical(attestation(request, report))).hex()
        if request["op"] == "enter":
            self.session = request["round"]
            self.choices = menu(request["books"], request["strategy"], request["rate"])
            self.values = {name: m["value"] for name, m in request["books"].items()}
            self.choice = None
            self.assigned = request.get("assignment", False)
            if self.assigned:
                payload = sheet(self.session, self.uid, request["digest"], self.choices)
                return dict(
                    menu=self.choices, signature=self.key.sign(canonical(payload)).hex()
                )
            return self.choices
        if request["op"] == "choose" and self.session == request["round"]:
            self.choice = respond(
                self.uid, self.values, self.choices, request["profile"]
            )
            return self.choice
        if request["op"] == "plan":
            w = [100, 150, 100, 200][self.uid - 1]
            if self.session == request["round"]:
                ask = 0
                if self.assigned:
                    self.choice = request["market"]
                    ask = requests(self.choices)[self.choice]
                if request["market"] != self.choice or request["ask"] != ask:
                    raise ValueError("different decision")
                terms = self.choices[self.choice]
                if request["mid"] != terms["mid"]:
                    raise ValueError("different forecast")
                w = terms["width"]
            prices = [[p - w, p + w] for p in request["mid"]]
            self.plan = (request, prices)
            return prices
        if request["op"] != "sign" or self.plan is None:
            raise ValueError("missing plan")
        plan, prices = self.plan
        posts = request["posts"]
        if len(posts) != 2:
            raise ValueError("incomplete partition")
        a, b = map(int, plan["market"].split("-"))
        for i, q in enumerate(posts):
            if (
                q["round"] != plan["round"]
                or q["maker"] != plan["maker"]
                or int(q["target"], 16) != a
                or q["parent"] != 256 * b + i
                or q["lots"] != plan["lots"]
                or [q["bid"], q["ask"]] != prices[i]
            ):
                raise ValueError("quote differs from plan")
        self.plan = None
        return sign(
            self.key, plan["round"], self.uid, plan["market"], plan["ask"], posts
        )


def serve(uid, *identity):
    token = sys.stdin.readline().strip()
    worker = Worker(uid, *identity)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != "/" or not secrets.compare_digest(
                self.headers.get("Authorization", ""), token
            ):
                self.send_error(403)
                return
            try:
                n = int(self.headers["Content-Length"])
                if not 0 < n <= 2_000_000:
                    raise ValueError()
                result = worker.handle(json.loads(self.rfile.read(n)))
                body = canonical(result)
            except Exception:
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 0.25
        done = threading.Event()

        def watch():
            sys.stdin.read()
            done.set()

        threading.Thread(target=watch, daemon=True).start()
        print(server.server_port, worker.key.ss58_address, flush=True)
        while not done.is_set():
            server.handle_request()


class Cluster:
    def __init__(self, wallet=None):
        self.nodes = []
        self.client = httpx.Client(trust_env=False, timeout=10)
        try:
            for uid, role in zip(
                (1, 2, 3, 4, 0, 0),
                ("miner1", "miner2", "miner3", "miner4", "owner", "validator"),
            ):
                args = [wallet, role] if wallet else []
                p = subprocess.Popen(
                    [sys.executable, "-B", "-m", "subnet.nodes", str(uid), *args],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                    env=child_env(),
                    cwd=Path(__file__).resolve().parents[1],
                )
                token = secrets.token_hex(32)
                self.nodes.append((p, token))
                p.stdin.write(token + "\n")
                p.stdin.flush()
            self.peers = [p.stdout.readline().strip().split() for p, _ in self.nodes]
            self.keys = [key for _, key in self.peers]
        except BaseException:
            self.stop()
            raise

    def stop(self):
        self.client.close()
        for p, _ in self.nodes:
            p.stdin.close()
        for p, _ in self.nodes:
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()

    def call(self, index, **data):
        p, token = self.nodes[index]
        if p.poll() is not None:
            raise ValueError("worker unavailable")
        port, _ = self.peers[index]
        try:
            return (
                self.client.post(
                    "http://127.0.0.1:" + port + "/",
                    headers={"Authorization": token},
                    json=data,
                )
                .raise_for_status()
                .json()
            )
        except httpx.HTTPError as e:
            raise ValueError("local worker did not confirm round") from e

    def confirm(self, inputs, output):
        with ThreadPoolExecutor(2) as pool:
            votes = list(
                pool.map(
                    lambda i: self.call(i, rpc_port=self.rpc_port, **inputs), [4, 5]
                )
            )
        check_votes(self.keys[4:], inputs, output, votes)
        return votes


if __name__ == "__main__":
    serve(int(sys.argv[1]), *sys.argv[2:])
