"""Loopback-only interface for the in-memory demo."""

from contextlib import asynccontextmanager
from threading import RLock
from typing import Annotated
import json
import os
from pathlib import Path
from .discovery import SAMPLE, refresh
from .entry import setup as inputs
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .local import Local, EVENTS, ROOT
from .reference import load

lock = RLock()


@asynccontextmanager
async def startup(app):
    app.state.discovery = json.loads(
        Path(os.environ.get("POSTERIOR_DISCOVERY", SAMPLE)).read_text()
    )
    inputs(app.state.discovery)
    app.state.lab = Local()
    try:
        yield
    finally:
        app.state.lab.stop()


app = FastAPI(lifespan=startup)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST" and request.headers.get("x-posterior-demo") != "local":
        return JSONResponse({"detail": "Local demo header required"}, status_code=403)
    return await call_next(request)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    round: str


class Order(Command):
    market: str
    branch: int = Field(ge=0, le=1)
    yes: bool
    lots: int = Field(ge=1, le=10000)
    limit: int = Field(gt=0, lt=10000)


class Listing(Command):
    a: int
    b: int


class Setup(Command):
    asks: list[Annotated[int, Field(ge=0, le=100)]] = Field(min_length=4, max_length=4)


class Outcome(Command):
    results: dict[str, bool]


def run(command, fn):
    with lock:
        lab = app.state.lab
        if command and command.round != lab.manifest["round"]:
            raise HTTPException(409, "Round changed. Refresh the page.")
        try:
            fn(lab)
            return JSONResponse(lab.state())
        except (ValueError, KeyError) as err:
            raise HTTPException(400, str(err)) from err


@app.get("/api/discovery")
def current():
    with lock:
        data = app.state.discovery
        _, source = inputs(data)
        return dict(data=data, source=source)


@app.post("/api/refresh")
def update(o: Command):
    with lock:
        previous = app.state.discovery
    try:
        data = refresh(previous)
        inputs(data)
    except (ValueError, TypeError, KeyError, IndexError, httpx.HTTPError) as err:
        raise HTTPException(
            503, "Could not verify every book. Previous snapshot retained."
        ) from err
    with lock:
        if (
            app.state.discovery is not previous
            or o.round != app.state.lab.manifest["round"]
        ):
            raise HTTPException(
                409, "The round or snapshot changed. Reload Polymarket."
            )
        app.state.discovery = data
        return current()


class Run(Command):
    digest: str
    assignment: bool = True


@app.post("/api/enter")
def enter(o: Run):
    with lock:
        data = app.state.discovery
        if (
            o.round != app.state.lab.manifest["round"]
            or o.digest != inputs(data)[1]["digest"]
        ):
            raise HTTPException(
                409, "The round or snapshot changed. Reload Polymarket."
            )
        # Keep the old EVM alive until every new order and both signatures pass.
        new = Local(discovery=data, assignment=o.assignment)
        old, app.state.lab = app.state.lab, new
        old.stop()
        return new.state()


@app.get("/api/network")
def network():
    def read(name):
        return json.loads((ROOT / "demo" / name).read_text())

    assignment = ROOT / "demo" / "market-testnet.observed.json"
    receipt = read("testnet.owner.json")
    path = ROOT / "demo" / "testnet.observed.json"
    return dict(
        receipt=receipt,
        assignment=read("market-testnet.validator.json"),
        revealed=read(assignment.name) if assignment.exists() else None,
        observed=read(path.name) if path.exists() else None,
        simulation=read("entry.json"),
    )


@app.get("/api/reference")
def reference():
    return load()


@app.get("/api/state")
def state():
    return run(None, lambda lab: None)


@app.get("/api/audit")
def audit():
    with lock:
        lab = app.state.lab
        return JSONResponse(
            {**lab.state(), "posted": lab.posts, "evidence": lab.evidence}
        )


@app.post("/api/buy")
def buy(o: Order):
    return run(o, lambda lab: lab.buy(o.market, o.branch, o.yes, o.lots, o.limit))


@app.post("/api/list")
def create(o: Listing):
    def add(lab):
        if "source" in lab.manifest:
            raise ValueError("Fixed experiment universe")
        name = lab.add(o.a, o.b)
        lab.post(name, 5, None, 200)

    return run(o, add)


@app.post("/api/close")
def close(o: Command):
    return run(o, lambda lab: lab.close())


@app.post("/api/resolve")
def resolve(o: Outcome):
    return run(o, lambda lab: lab.resolve({int(i): v for i, v in o.results.items()}))


@app.post("/api/setup")
def setup(o: Setup):
    return run(o, lambda lab: lab.reset(o.asks))


@app.post("/api/reset")
def reset(o: Command):
    return run(o, lambda lab: lab.reset())


@app.get("/api/suggest/{target}")
def suggest(target: int):
    with lock:
        choices = {
            str(i): q
            for i, (q, _) in EVENTS.items()
            if i != target and f"{target}-{i}" not in app.state.lab.markets
        }
    if not choices or target not in EVENTS:
        raise HTTPException(400, "No remaining conditions")
    try:
        prompt = f"Choose the event most relevant to forecasting this target: {EVENTS[target][0]} Candidates: {choices}. Return its id and one short reason in English."
        schema = {
            "type": "object",
            "required": ["id", "reason"],
            "properties": {
                "id": {"type": "string", "enum": list(choices)},
                "reason": {"type": "string"},
            },
        }
        with httpx.Client(timeout=60, trust_env=False) as client:
            response = client.post(
                "http://127.0.0.1:11434/api/generate",
                json={
                    "model": "qwen3.5:2b",
                    "prompt": prompt,
                    "stream": False,
                    "think": False,
                    "format": schema,
                    "options": {"temperature": 0, "num_predict": 128},
                },
            )
            data = json.loads(response.raise_for_status().json()["response"])
        if data["id"] not in choices:
            raise ValueError()
        return dict(id=data["id"], reason=str(data["reason"])[:260])
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as e:
        raise HTTPException(
            503, "Local Ollama model unavailable. Choose a condition manually."
        ) from e


app.mount("/research", StaticFiles(directory=ROOT / "docs", html=True), name="research")
app.mount("/", StaticFiles(directory=ROOT / "subnet" / "web", html=True), name="ui")
