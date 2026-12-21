import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const page = await browser.newPage({
    viewport: { width: 1360, height: 910 },
  });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (e) => {
    if (e.type() === "error") errors.push(e.text());
  });
  const click = (label) =>
    page.getByRole("button", { name: label, exact: true }).click();
  const ready = () => page.waitForSelector("#qty");
  await page.goto("http://127.0.0.1:" + (process.env.POSTERIOR_PORT || "8729"));
  await ready();
  await click("Polymarket");
  await page.getByText("BTC | SOL", { exact: true }).waitFor();
  await click("Markets");
  await ready();
  await page.screenshot({ path: "/tmp/posterior-desktop.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "/tmp/posterior-mobile.png", fullPage: true });
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.locator('[data-action="price:1-3:1:1"]').click();
  assert.match(
    await page.locator("aside").innerText(),
    /If the final ends in 90 minutes/,
  );
  assert.match(
    await page.locator("[data-action=buy]").innerText(),
    /Buy 10 NO for 6.2 shares/,
  );
  assert.equal((await page.locator("aside").boundingBox()).y < 400, true);
  await page.locator('[data-action="price:1-2:0:0"]').click();
  await page.setViewportSize({ width: 1360, height: 910 });
  await page.locator("[data-action=buy]").click();
  await page.getByText("90 available", { exact: true }).waitFor();
  await click("Buy NO");
  await page.locator("[data-action=buy]").click();
  await page.getByText("90 available", { exact: true }).nth(1).waitFor();
  await click("+ Create market");
  await click("Create");
  await page.getByText("Argentina scores first", { exact: true }).waitFor();
  await click("Positions");
  await page.getByText("2 trades").waitFor();
  await click("Close round");
  await click("Confirm");
  await page.getByText("Verified target weights").waitFor();
  await page.screenshot({ path: "/tmp/posterior-weights.png" });
  await click("Resolve events");
  await click("Redeem");
  await page.getByText("2 trades").waitFor();
  const state = await page.evaluate(() =>
    fetch("/api/state").then((x) => x.json()),
  );
  assert.deepEqual(
    state.trades.map((t) => t.payout),
    [10, 0],
  );
  assert.deepEqual(state.report.weights, { 0: 60, 1: 20, 3: 20 });
  await click("Subnet");
  await click("Edit bids");
  await page.locator("#ask2").fill("13");
  await click("Run auction");
  await page.getByText("13 units", { exact: true }).waitFor();
  await click("Close round");
  await click("Confirm");
  await page.getByText("Verified target weights").waitFor();
  await click("Resolve events");
  await click("Redeem");
  await page.getByText("0 trades").waitFor();
  await click("New round");
  await click("Confirm");
  await ready();
  await click("Polymarket");
  await page.getByText(/Bittensor Testnet/).waitFor();
  for (const tx of ["8709949-0006", "8710423-0007"])
    await page.getByText(tx, { exact: true }).waitFor();
  assert.equal(
    await page.getByText("Pending reveal", { exact: true }).count(),
    0,
  );
  await page.getByText("12,421", { exact: true }).waitFor();
  await page.screenshot({ path: "/tmp/pm-desktop.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  const fits = async () =>
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  await fits();
  await click("Run with four miners");
  await click("Start round");
  await page.waitForSelector(".condition");
  await fits();
  await page.screenshot({ path: "/tmp/pm-mobile.png", fullPage: true });
  await page.setViewportSize({ width: 1360, height: 910 });
  await page.screenshot({ path: "/tmp/pm-market.png" });
  await page.locator("[data-action=buy]").click();
  await page.getByText("90 available", { exact: true }).waitFor();
  await click("Subnet");
  await page.getByText("Signed requests").waitFor();
  await click("Close round");
  await click("Confirm");
  await page.getByText("Verified target weights").waitFor();
  await page.screenshot({ path: "/tmp/pm-weights.png" });
  await click("Resolve events");
  await click("Redeem");
  await page.getByText("1 trade", { exact: true }).waitFor();
  const audit = await page.evaluate(() =>
    fetch("/api/audit").then((x) => x.json()),
  );
  assert.deepEqual(audit.report.weights, { 0: 71098, 1: 13475, 3: 15427 });
  assert.equal(audit.trades[0].payout, 10);
  await click("New round");
  await click("Confirm");
  await ready();
  await click("Polymarket");
  await click("Run with four miners");
  await page.selectOption("#funding", "before");
  await click("Start round");
  await page.waitForSelector(".condition");
  await click("Subnet");
  await page.getByText("Entry decisions").waitFor();
  await click("Close round");
  await click("Confirm");
  await page.getByText("Verified target weights").waitFor();
  const control = await page.evaluate(() =>
    fetch("/api/audit").then((x) => x.json()),
  );
  assert.deepEqual(control.report.weights, { 0: 19, 1: 50, 2: 31 });
  await click("Resolve events");
  await click("Redeem");
  await page.getByText("0 trades", { exact: true }).waitFor();
  await click("New round");
  await click("Confirm");
  await ready();
  await page.goto(new URL("/research/", page.url()).href);
  await page.locator("#papers").waitFor();
  for (const a of await page.locator("#papers a").all()) {
    const response = await page.request.get(await a.evaluate((el) => el.href));
    assert.equal(response.status(), 200);
    assert.equal(response.headers()["content-type"], "application/pdf");
  }
  await page.locator("video").evaluate(async (v) => {
    v.muted = true;
    await v.play();
    if (v.duration < 80 || v.duration > 150)
      throw new Error("unexpected recording duration");
    v.pause();
  });
  assert.deepEqual(errors, []);
  console.log("Browser workflow passed");
} finally {
  await browser.close();
}
