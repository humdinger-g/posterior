const weight = (x) => num((x * 100) / state.manifest.budget);
const names = {
  5194534: "Iranian regime falls",
  3399468: "Ceasefire",
  7362364: "H200 above $6.50",
  7277467: "B300 above $10.50",
  7612115: "ETH hits $1,300",
  7494930: "SOL hits $40",
};
function abbreviation(i) {
  const id = Object.keys(state.manifest.source.ids).find(
    (id) => state.manifest.source.ids[id] == i,
  );
  return names[id] || "PM " + Number(id);
}
const safe = (text) =>
  String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const stamp = (x) => safe(x.slice(0, 19).replace("T", " ")) + " UTC";
let discovery, network;
function discoveryView() {
  const { data: d, source: s } = discovery;
  const link = (id) =>
    '<a href="https://gamma-api.polymarket.com/markets/' +
    Number(id) +
    '" target="_blank" rel="noopener">' +
    safe(d.markets[id].question) +
    "</a>";
  const marketRows = Object.values(s.books).map((m) => [
    link(m.target),
    pct(m.a),
    link(m.condition),
    pct(m.b),
    m.value,
  ]);
  const { receipt: r, observed: o, simulation: t } = network;
  return `<h1>Polymarket pairs</h1>
   <section class="panel stack">
   <p>The scanner found ${d.candidates} eligible markets and sent ${Object.keys(d.shortlist).length} to ${safe(d.model)}. Of ${d.suggestions.length} proposed pairs, the auction takes three with distinct underlying events and compatible deadlines.</p>
   ${table(["Target", "Price", "Condition", "Price", "Cap"], marketRows)}
   <p>YES midpoints at ${stamp(d.fetched)}. Caps scale with the geometric mean of the two markets’ 24-hour volumes at selection.</p>
   <div class="controls">${button("Run with four miners", "enter", "primary")}${button("Refresh prices", "refresh")}</div>
   <small>Refresh reads public books and hourly prices. The four model responses from ${stamp(d.planned || d.fetched)} stay fixed. All orders execute locally.</small>
   <details><summary>Dealer instructions and half-spreads</summary>
   ${table(
     ["Miner", "Instruction", "Half-spread"],
     d.plans.map((p, i) => [
       "UID " + (i + 1),
       safe(p.mandate),
       p.width + " bp",
     ]),
   )}
   <a href="/api/discovery" target="_blank">Source data and model responses</a></details></section>
   <section class="panel stack"><h2>Bittensor Testnet · subnet ${r.netuid}</h2>
   <p>Each row comes from a signed round. The network stores the weights as integers, scaled so the largest is 65,535.</p>
   ${table(
     [
       "Round",
       "Signer",
       "Extrinsic",
       "Finalized block",
       "UID 0",
       "UID 1",
       "UID 3",
     ],
     [
       ["Football", r, o],
       ["Polymarket", network.assignment, network.revealed],
     ].map(([label, tx, obs]) => [
       label,
       "UID " + tx.uid,
       safe(tx.tx),
       obs?.matches ? obs.block : "Pending reveal",
       ...[0, 1, 3].map((id) => {
         const v = obs?.weights.find((x) => x[0] === id)?.[1];
         return v === undefined ? "—" : v.toLocaleString("en-US");
       }),
     ]),
   )}
   <small>Submitted shares in UID order 0, 1, 3. Football 60%, 20%, 20%. Polymarket 71.098%, 13.475%, 15.427%.</small>
   <a href="/api/network" target="_blank">Transaction and simulation records</a></section>
   <section class="panel stack"><h2>Dealer entry over ${t.rounds_per_policy.toLocaleString("en-US")} draws per policy</h2>
   <p>Each dealer can fund one book. The same cost draws determine the bids in both auctions. Net value equals the caps on covered markets less the cost of funding them.</p>
   ${table(
     [
       "Funding rule",
       "Both slots filled",
       "Mean dealer weight",
       "Mean net value",
     ],
     [
       [
         "After selection",
         t.recorded.assigned_full,
         t.recorded.assigned_paid,
         t.recorded.assigned_net,
       ],
       [
         "Before selection",
         t.recorded.full,
         t.recorded.paid,
         t.recorded.potential,
       ],
     ].map(([name, f, v, g]) => [
       name,
       pct(f * 10000),
       v.toFixed(2),
       g.toFixed(2),
     ]),
   )}</section>`;
}
function decisions(s) {
  if (state.manifest.mode === "assignment")
    return `<section class="panel stack"><h2>Signed requests</h2>
 <p>Each miner offers to fund one market. The validators compare every feasible assignment before the two winners post orders.</p>
 ${table(
   ["Miner", ...Object.keys(s.books).map((k) => pair(k)), "Assignment"],
   s.profile.map((m, i) => [
     "UID " + (i + 1),
     ...Object.keys(s.books).map((k) => s.menus[i][k]?.cost ?? "—"),
     m ? pair(m) : "—",
   ]),
 )}
 <small>Both validators signed the allocation before the first deposit. Only miners who deliver receive weight.</small></section>`;
  return `<section class="panel stack"><h2>Entry decisions</h2>
   <p>Each dealer can fund one book. A dealer pays its entry cost even if it loses the auction. Since winning adds no further cost, every entrant requests zero.</p>
   ${table(
     [
       "Miner",
       ...Object.keys(s.books).map((k) => "Cost · " + pair(k)),
       "Choice",
     ],
     s.profile.map((m, i) => [
       "UID " + (i + 1),
       ...Object.keys(s.books).map((k) => s.menus[i][k]?.cost ?? "—"),
       m ? pair(m) : "Sit out",
     ]),
   )}
   <small>Costs and awards use the same simulated units. The four miners took turns until no one could profit from switching.</small></section>`;
}
const $ = (s) => document.querySelector(s);
let state,
  page = "markets",
  market = "1-2",
  branch = 0,
  yes = true,
  size = 10,
  busy = false,
  timer;
const pct = (x) => +(x / 100).toFixed(2) + "%";
const num = (x) => Number(x.toFixed(5)).toString();
const eventTitles = [
  "",
  "Argentina to beat France in the World Cup final",
  "Messi to start the final",
  "Final to go to extra time",
  "Argentina to score first",
  "Economy to enter recession",
  "Central bank to cut rates",
];
const eventName = (i) =>
  state.manifest.source ? safe(state.events[i][0]) : eventTitles[i];
const row = (x, y) => `<div class="row"><p>${x}</p><span>${y}</span></div>`;
const button = (text, action, style = "") =>
  `<button class="${style}" data-action="${action}">${text}</button>`;
const table = (cols, rows) =>
  `<div class="scroll"><table><thead><tr>${cols.map((x) => "<th>" + x + "</th>").join("")}</tr></thead><tbody>${rows.map((r) => "<tr>" + r.map((x) => "<td>" + x + "</td>").join("") + "</tr>").join("")}</tbody></table></div>`;
function toast(message) {
  clearTimeout(timer);
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  timer = setTimeout(() => ($("#toast").hidden = true), 4200);
}
async function request(path, data) {
  const r = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Posterior-Demo": "local",
          },
          body: JSON.stringify({ round: state.manifest.round, ...data }),
        }
      : {},
  );
  const obj = await r.json();
  if (!r.ok)
    throw Error(
      typeof obj.detail === "string" ? obj.detail : "Check order parameters",
    );
  return obj;
}
const label = (i) => ["YES", "NO"][i];
const short = (i) =>
  state.manifest.source
    ? abbreviation(i)
    : [
        "",
        "World Cup final",
        "Messi starts",
        "Extra time",
        "First goal",
        "Recession",
        "Rate cut",
      ][i];
let snapshot;
function reference() {
  return `${discoveryView()}<h2>Bounds from a second snapshot</h2>
 <section class="panel stack">
 <p>Saved ${safe(snapshot.fetched.slice(0, 16).replace("T", " "))} UTC. Each row links to the source market. Trading here uses a separate simulation.</p>
 ${table(
   ["ID", "Question", "Bid", "Ask", "24h volume"],
   Object.entries(snapshot.markets).map(([id, m]) => [
     id,
     '<a href="https://gamma-api.polymarket.com/markets/' +
       Number(m.id) +
       '" target="_blank" rel="noopener">' +
       safe(m.question) +
       "</a>",
     m.bestBid.toFixed(3),
     m.bestAsk.toFixed(3),
     Math.round(m.volume24hr).toLocaleString("en-US"),
   ]),
 )}
 </section>
 <section class="panel stack"><h2>What can the parent prices tell us?</h2>
 <p>Treat each midpoint as a probability. These are the lowest and highest conditional probabilities consistent with both prices. A conditional order book would let traders quote this uncertainty directly.</p>
 ${table(
   ["Target | condition", "Minimum", "Maximum"],
   snapshot.pairs.map((x) => [x.pair, pct(x.low * 10000), pct(x.high * 10000)]),
 )}
 <p>The BTC and SOL prices permit any value from ${pct(snapshot.pairs[0].low * 10000)} to ${pct(snapshot.pairs[0].high * 10000)} for BTC given SOL.</p></section>`;
}
const pair = (k) => k.split("-").map(short).join(" | ");
function render() {
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("current", page === b.dataset.page));
  const end = state.report,
    paid = Object.keys(state.results).length;
  const next = paid
    ? button("New round", "reset")
    : end
      ? button("Resolve events", "resolve", "primary")
      : button("Close round", "close");
  $(".actions").innerHTML =
    page === "reference"
      ? ""
      : next +
        (page === "markets" && !end && !state.manifest.source
          ? button("+ Create market", "create", "primary")
          : "");
  $("#root").innerHTML =
    (page === "reference"
      ? reference()
      : page === "markets"
        ? markets()
        : page === "positions"
          ? "<h1>Your positions</h1>" + positions()
          : "<h1>Liquidity auction</h1>" + subnet()) +
    (page === "reference"
      ? ""
      : `<footer>${state.manifest.source ? "Polymarket inputs · Simulated trading" : "Fictional events and balances"} · ${paid ? "Settled" : end ? "Closed" : "Trading open"} <a href="/api/audit" target="_blank">Round data ↗</a></footer>`);
  if (page === "markets" && !end) {
    $("#qty").oninput = (e) => {
      size = Number(e.target.value);
      ticket();
    };
    ticket();
  }
}
const scenarios = [
  [],
  ["Argentina wins the final", "France wins the final"],
  ["Messi starts", "Messi doesn’t start"],
  ["The final goes to extra time", "The final ends in 90 minutes"],
  ["Argentina scores first", "Argentina doesn’t score first"],
  ["A recession begins", "The economy avoids recession"],
  ["The central bank cuts rates", "The central bank holds or raises rates"],
];
function scenario(k, i) {
  if (state.manifest.source)
    return short(state.markets[k].b) + " resolves " + label(i);
  return scenarios[state.markets[k].b][i];
}
const formatPrice = (bp) =>
  (bp / 10000).toFixed(bp % 10 ? 4 : bp % 100 ? 3 : 2);
function condition(k, i) {
  const id = state.markets[k].b;
  const phrase = scenario(k, i);
  return state.manifest.source || id === 1 || id === 2 || id === 4
    ? phrase
    : phrase[0].toLowerCase() + phrase.slice(1);
}
function priceCell(k, i, side) {
  const q = state.markets[k].quotes.filter(
    (x) => x.branch === i && x.remaining[side] > 0,
  );
  if (state.report || !q.length) return '<span class="empty">—</span>';
  const price = Math.min(...q.map((x) => (side ? 10000 - x.bid : x.ask)));
  const chosen = k === market && i === branch && side === Number(!yes);
  return `<button class="price ${side ? "no" : "yes"} ${chosen ? "active" : ""}" aria-pressed="${chosen}" aria-label="Buy ${label(side)} at ${formatPrice(price)} if ${scenario(k, i)}" data-action="price:${k}:${i}:${side}">${formatPrice(price)}</button>`;
}
function compare(k, i, base) {
  const m = state.markets[k],
    p = m.mid[i],
    w = state.events[m.b][1],
    d = (p - base) / 100;
  const chosen = k === market && i === branch;
  return `<div class="line ${chosen ? "chosen" : ""}">
 <button data-action="select:${k}:${i}" aria-pressed="${chosen}" class="compare">
 <span class="name">${scenario(k, i)}<small>${pct(i ? 10000 - w : w)} chance</small></span>
 <span class="plot" style="--base:${pct(base)};--p:${pct(p)};--from:${pct(Math.min(base, p))};--length:${pct(Math.abs(base - p))}"><i></i></span>
 <span class="prob">${pct(p)}<small>${d > 0 ? "+" : ""}${+d.toFixed(2)} pp</small></span></button>
 ${priceCell(k, i, 0)}${priceCell(k, i, 1)}</div>`;
}
function markets() {
  const m = state.markets[market],
    base = state.events[m.a][1];
  const all = Object.entries(state.markets),
    targets = [...new Set(all.map(([, x]) => x.a))];
  const q = m.quotes.filter((x) => x.branch === branch);
  return `<div class="switcher">${targets.map((a) => button(short(a), "pick:" + all.find(([, x]) => x.a === a)[0], m.a === a ? "current" : "")).join("")}</div>
 <div class="grid"><article>
 <h1>${eventName(m.a)}</h1>
 <div class="baseline">Unconditional probability <b>${pct(base)}</b></div>
 ${
   state.manifest.source
     ? '<p class="condition">' +
       all
         .filter(([, x]) => x.a === m.a)
         .map(([, x]) => short(x.b) + " · " + eventName(x.b))
         .join("<br>") +
       "</p>"
     : ""
 }
 ${!q.length ? '<p class="condition">No miner funded this book. The forecasts below are indicative.</p>' : ""}
 <div class="line headings"><div class="compare"><span>Scenario</span><div class="scale"><span>0%</span>${base > 1400 && base < 8600 ? '<b style="left:' + pct(base) + '">' + pct(base) + "</b>" : ""}<span>100%</span></div><span>Forecast</span></div><span>Buy YES</span><span>Buy NO</span></div>
 ${all
   .filter(([, x]) => x.a === m.a)
   .map(([k]) => compare(k, 0, base) + compare(k, 1, base))
   .join("")}
 <section class="book"><h2>Order book <span>${scenario(market, branch)}</span></h2>
 ${table(
   ["Miner", "YES bid", "YES ask", "YES size", "NO size"],
   q.map((x) => [
     "UID " + x.uid,
     formatPrice(x.bid),
     formatPrice(x.ask),
     ...x.remaining.map((y) =>
       state.report
         ? "Closed"
         : y / 100 + '<span class="units"> available</span>',
     ),
   ]),
 )}
 </section>
 <details><summary>Market details</summary>${row("Mutual information", m.mi.toFixed(4) + " bits")}${row("Creator fees", num(m.reward))}${row("Market fees", num(m.fees))}</details>
 </article>
 <aside class="stack"><h2>${state.report ? "Round closed" : "Order ticket"}</h2>
 <div class="summary">${eventName(m.a)}<p>If ${condition(market, branch)}</p></div>
 ${
   state.report
     ? button("View positions", "positions")
     : `<div class="split">${button("Buy YES", "yes", "yes " + (yes ? "active" : ""))}${button("Buy NO", "no", "no " + (!yes ? "active" : ""))}</div>
 <label>Contracts<input id="qty" type="number" step="0.01" min="0.01" max="100" value="${size}"></label>
 <div id="ticket" class="stack"></div>`
 }
 </aside></div>`;
}
function quote() {
  const m = state.markets[market];
  const lots = Math.round(size * 100);
  if (!(lots > 0 && lots <= 10000 && Math.abs(lots - size * 100) < 1e-7))
    return null;
  const prices = m.quotes
    .filter((x) => x.branch === branch && x.remaining[yes ? 0 : 1] >= lots)
    .map((x) => (yes ? x.ask : 10000 - x.bid));
  if (!prices.length) return null;
  return { market, branch, yes, lots, limit: Math.min(...prices) };
}
function ticket() {
  const o = quote();
  if (!o) {
    $("#ticket").innerHTML = !state.markets[market].quotes.length
      ? "<p>No executable orders in this market.</p>"
      : "<p>Enter a size covered by a single quote, in increments of 0.01.</p>";
    return;
  }
  const w = state.events[state.markets[market].b][1];
  const cost = (size * o.limit) / 10000,
    cash = (cost * (branch ? 10000 - w : w)) / 10000;
  const total = cash * 1.01;
  $("#ticket").innerHTML =
    `${row("Price per claim", formatPrice(o.limit))}${row("Condition shares", num(cost))}${row("Cash equivalent", num(cash))}${row("Fee (1%)", num(cash * 0.01))}<div class="total">${row("Total cash equivalent", num(total))}</div>
    ${button("Buy " + size + " " + (yes ? "YES" : "NO") + " for " + num(cost) + " shares", "buy", "primary " + (yes ? "yes" : "no"))}
    <section class="risk"><h3>Settlement</h3>${row((state.manifest.source ? "Target resolves " + (yes ? "YES" : "NO") : scenarios[state.markets[market].a][yes ? 0 : 1]) + " and " + condition(market, branch), num(size))}${row("Otherwise", "0")}
    <small>A failed condition pays zero. You lose the shares spent on this claim.</small></section>`;
}
function positions() {
  return `<section class="panel stack"><h2>${state.trades.length} ${state.trades.length === 1 ? "trade" : "trades"}</h2>${
    state.trades.length
      ? table(
          ["Market", "Branch", "Side", "Claims", "Cost + fee", "Payout", "Tx"],
          state.trades.map((t) => [
            pair(t.market),
            label(t.branch),
            t.yes ? "YES" : "NO",
            t.lots / 100,
            num(t.cash + t.fee),
            t.payout ?? "Pending",
            t.tx.slice(0, 12) + "…",
          ]),
        )
      : "<p>Buy a conditional claim to see its cost and settlement here.</p>"
  }
 ${button("Back to markets", "markets")}</section>`;
}
function subnet() {
  const a = state.auction,
    r = state.report;
  return `<div class="stack">${state.manifest.source ? decisions(state.manifest.source) : ""}<div class="panel stack"><div class="row"><h2>Reverse VCG · ${state.manifest.slots} slots</h2>${state.manifest.source ? "" : button("Edit bids", "setup")}</div>
 <p>100 weight units available. Each offer covers 100 claims per side in both branches. Maximum spread is 4 percentage points.</p>
 ${table(
   ["Market", "Miner", "Cap", "Request", "Surplus", "Award"],
   state.offers.map(({ data: d }) => {
     const v = state.markets[d.market].value;
     return [
       pair(d.market),
       "UID " + d.uid,
       weight(v),
       weight(d.ask),
       weight(v - d.ask),
       a.awards[d.uid] ? weight(a.awards[d.uid].payment) : "—",
     ];
   }),
 )}
 <p>Winning surplus is ${weight(a.surplus)}. The validator removes each winner’s bids and recalculates the best alternative.</p></div>
 <div class="panel stack"><h2>${r ? "Verified target weights" : "Provisional awards"}</h2>
 ${Object.entries(a.awards)
   .map(([id, x]) =>
     row(
       "UID " +
         id +
         " · " +
         weight(x.ask) +
         " + " +
         weight(a.surplus) +
         " − " +
         weight(x.alternative),
       weight(x.payment) + " units",
     ),
   )
   .join("")}
 ${
   r
     ? table(
         ["Destination", "Weight", "SDK u16"],
         Object.entries(r.weights).map(([k, v]) => [
           Number(k) === state.manifest.burn_uid ? "Burn key" : "UID " + k,
           weight(v) + "%",
           r.u16[k],
         ]),
       )
     : "<p>Close the round to verify the duration and inventory of each quote.</p>"
 }
 <details><summary>${state.receipts[r ? "report" : "auction"].length} local validators signed the ${r ? "weights" : "auction"}</summary>
 ${state.manifest.validators.map((key, i) => "<small>" + key + "<br>Signature " + state.receipts[r ? "report" : "auction"][i] + "</small>").join("<br>")}
 <small>Local contract ${state.manifest.book}</small></details></div></div>`;
}
function dialog(title, body, save, submit) {
  const d = $("#modal");
  d.innerHTML = `<form class="stack"><h2>${title}</h2>${body}<small id="warning"></small><div class="row">${button("Cancel", "cancel")}<button class="primary" type="submit">${save}</button></div></form>`;
  d.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    if (busy) return;
    busy = true;
    $("#warning").textContent = "Working…";
    try {
      await submit();
      d.close();
      render();
    } catch (x) {
      $("#warning").textContent = x.message;
    } finally {
      busy = false;
    }
  };
  d.showModal();
}
async function act(action) {
  if (action === "reference")
    [snapshot, discovery, network] = await Promise.all(
      ["reference", "discovery", "network"].map((x) => request(x)),
    );
  if (action === "refresh") {
    discovery = await request("refresh", {});
    render();
    toast("Public prices updated");
    return;
  }
  if (action === "enter") {
    dialog(
      "Start a Polymarket round",
      "<p>This replaces the current local balances and positions. The miners use the displayed snapshot.</p><label>Funding rule<select id='funding'><option value='after'>Winners fund after selection</option><option value='before'>Fund before selection</option></select></label>",
      "Start round",
      async () => {
        state = await request("enter", {
          digest: discovery.source.digest,
          assignment: $("#funding").value === "after",
        });
        market =
          Object.keys(state.markets).find(
            (k) => state.markets[k].quotes.length,
          ) || "1-2";
        page = "markets";
        branch = 0;
        size = 10;
        yes = true;
      },
    );
    return;
  }
  if (action === "cancel") {
    $("#modal").close();
    return;
  }
  if (action === "setup") {
    dialog(
      "New auction",
      "<p>Replaces all local positions and quotes. Enter the minimum subsidy per miner.</p>" +
        state.offers
          .map(
            ({ data: d }) =>
              `<label>UID ${d.uid} · ${pair(d.market)}<input type="number" min="0" max="100" step="1" id="ask${d.uid}" value="${d.ask}" required></label>`,
          )
          .join(""),
      "Run auction",
      async () => {
        const asks = [1, 2, 3, 4].map((i) => Number($("#ask" + i).value));
        state = await request("setup", { asks });
        market = "1-2";
        branch = 0;
        size = 10;
      },
    );
    return;
  }
  if (action === "create") {
    const options = Object.keys(state.events)
      .map((i) => `<option value="${i}">${eventName(i)}</option>`)
      .join("");
    dialog(
      "Create market",
      `<label>Target<select id="a">${options}</select></label><label>Condition<select id="b">${options}</select></label>${button("Suggest with local AI", "suggest")}<p id="reason">New markets receive demo quotes and can enter a future auction.</p>`,
      "Create",
      async () => {
        const a = +$("#a").value,
          b = +$("#b").value;
        state = await request("list", { a, b });
        market = a + "-" + b;
        branch = 0;
      },
    );
    $("#b").value = "4";
    return;
  }
  if (action === "suggest") {
    $("#reason").textContent = "Asking local model…";
    try {
      const x = await request("suggest/" + $("#a").value);
      $("#b").value = x.id;
      $("#reason").textContent = x.reason;
    } catch (e) {
      $("#reason").textContent = e.message;
    }
    return;
  }
  if (action === "resolve") {
    dialog(
      "Set demo outcomes",
      Object.entries(state.events)
        .map(
          ([i, [q]]) =>
            `<label>${safe(q)}<select id="r${i}"><option>YES</option><option>NO</option></select></label>`,
        )
        .join(""),
      "Redeem",
      async () => {
        const results = Object.fromEntries(
          Object.keys(state.events).map((i) => [
            i,
            $("#r" + i).value === "YES",
          ]),
        );
        state = await request("resolve", { results });
        page = "positions";
      },
    );
    return;
  }
  if (action === "close" || action === "reset") {
    dialog(
      action === "close" ? "Close trading?" : "Reset local balances?",
      action === "close"
        ? "<p>Advance the EVM clock, release unused collateral and verify the round.</p>"
        : "<p>The current trades and receipts will be cleared.</p>",
      "Confirm",
      async () => {
        state = await request(action, {});
        page = action === "close" ? "subnet" : "markets";
        market = "1-2";
        yes = true;
        branch = 0;
        size = 10;
      },
    );
    return;
  }
  if (action !== "buy") $("#toast").hidden = true;
  if (action === "buy") {
    const order = quote();
    if (!order) return;
    state = await request("buy", order);
    toast(
      "Filled " +
        size +
        " claims · " +
        state.trades.at(-1).tx.slice(0, 14) +
        "…",
    );
  } else if (/^(price|select):/.test(action)) {
    const [type, k, i, side] = action.split(":");
    market = k;
    branch = Number(i);
    if (type === "price") yes = side === "0";
  } else if (action.startsWith("pick:")) {
    market = action.split(":")[1];
    branch = 0;
  } else if (["yes", "no"].includes(action)) yes = action === "yes";
  else page = action;
  render();
  if (action.startsWith("price:") && matchMedia("(max-width:900px)").matches)
    $("aside").scrollIntoView({ block: "start" });
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-action],button[data-page]");
  if (!b) return;
  e.preventDefault();
  if (busy) return;
  busy = true;
  b.disabled = true;
  try {
    await act(b.dataset.action || b.dataset.page);
  } catch (err) {
    toast(err.message);
  } finally {
    busy = false;
    b.disabled = false;
  }
});
request("state")
  .then((s) => {
    state = s;
    render();
  })
  .catch((e) => ($("#root").textContent = e.message));
