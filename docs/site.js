const $ = (id) => document.getElementById(id);
const n = (x) => Number(x.toFixed(2)).toLocaleString("en-US");
function wire(id, update) {
  const refresh = () => update(Number($(id).value));
  $(id).addEventListener("input", refresh);
  refresh();
}
wire("price", (p) => {
  const x = 60 + 4.19 * p;
  $("chance").textContent = p + "%";
  $("cursor").setAttribute("d", "M" + x + " 32V272");
  for (const [id, start, bench] of [["market", 65, 25], ["model", 75, 10]]) {
    const value = (p * start + (100 - p) * bench) / 100;
    $(id + "Odds").textContent = n(value) + "%";
    $(id + "Point").setAttribute("cx", x);
    $(id + "Point").setAttribute("cy", 272 - 3 * value);
  }
});
function rows(id, data) {
  $(id).innerHTML = data
    .map(
      ([a, b, c]) =>
        "<tr><th>" + a + "</th><td>" + b + "</td><td>" + c + "</td></tr>",
    )
    .join("");
}
const dollars = (x) =>
  Math.abs(x).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 3,
  });
wire("contracts", (quantity) => {
  const cost = quantity * 0.66 * 0.60;
  const expectedPayout = quantity * 0.60 * 0.75;
  const loss = "−" + dollars(cost);
  $("quantity").textContent = quantity;
  rows("profits", [
    ["Messi starts, Argentina wins", "45%", "+" + dollars(quantity - cost)],
    ["Messi starts, France wins", "15%", loss],
    ["Messi doesn’t start", "40%", loss],
  ]);
  $("cost").textContent =
    "Cost " + dollars(cost) + ". Expected profit " + dollars(expectedPayout - cost);
});
function coverage(M) {
  let lo = 0,
    hi = 1;
  for (let i = 0; i < 60; i++) {
    const p = (lo + hi) / 2;
    if (p * M < (1 - p) ** 15) lo = p;
    else hi = p;
  }
  return 100 * (1 - (1 - lo) ** 16);
}
wire("branches", (k) => {
  $("count").textContent = k;
  for (const [id, M] of [
    ["fixed", 2],
    ["cash", k],
  ]) {
    const pct = coverage(M);
    $(id).textContent = pct.toFixed(1) + "%";
    $(id + "Bar").style.width = pct + "%";
  }
});
