import { chromium } from "playwright-core";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(new URL("../docs/index.html", import.meta.url).href);
  for (const width of [320, 375, 390, 430, 700, 768, 801, 910, 1150, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "layout " + width,
    );
    if ([390, 1440].includes(width))
      await page.screenshot({ path: "/tmp/paper-home-" + width + ".png" });
  }
  for (const [p, market, model] of [
    [0, "25%", "10%"], [60, "49%", "49%"], [90, "61%", "68.5%"], [100, "65%", "75%"],
  ]) {
    await page.fill("#price", String(p));
    assert.equal(await page.innerText("#marketOdds"), market);
    assert.equal(await page.innerText("#modelOdds"), model);
  }
  const grid = readFileSync(
    new URL("../paper/coverage.dat", import.meta.url),
    "utf8",
  )
    .trim()
    .split("\n")
    .slice(1);
  for (const line of grid) {
    const [k, fixed, cash] = line.split(" ");
    await page.fill("#branches", k);
    for (const [id, p] of [
      ["fixed", fixed],
      ["cash", cash],
    ])
      assert.equal(
        await page.innerText("#" + id),
        (100 * Number(p)).toFixed(1) + "%",
      );
  }
  for (const i of [1, 10, 100]) {
    await page.fill("#contracts", String(i));
    assert.equal(
      await page.innerText("#cost"),
      "Cost $" + (0.396 * i).toFixed(i === 1 ? 3 : 2) + ". Expected profit $" + (0.054 * i).toFixed(i === 1 ? 3 : 2),
    );
    const gain = "+$" + (0.604 * i).toFixed(i === 1 ? 3 : 2);
    const loss = "−$" + (0.396 * i).toFixed(i === 1 ? 3 : 2);
    assert.deepEqual(await page.locator("#profits td:last-child").allTextContents(),
      [gain, loss, loss]);
  }
  assert.deepEqual(errors, []);
  console.log(
    "10 layouts, " + grid.length + " coverage pairs and 3 trade sizes checked",
  );
} finally {
  await browser.close();
}
