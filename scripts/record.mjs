import { chromium } from "playwright-core";
import { copyFileSync, renameSync, mkdirSync } from "node:fs";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { setTimeout as delay } from "node:timers/promises";

mkdirSync("dist", { recursive: true });
const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1080 } });
const encoder = spawn(
  "ffmpeg",
  [
    "-hide_banner",
    "-loglevel",
    "error",
    "-y",
    "-f",
    "image2pipe",
    "-c:v",
    "mjpeg",
    "-framerate",
    "10",
    "-i",
    "-",
    "-vf",
    "scale=1440:1080,fps=20,format=yuv420p",
    "-preset",
    "veryfast",
    "-crf",
    "18",
    "-c:v",
    "libx264",
    "-movflags",
    "+faststart",
    "dist/walkthrough.mp4",
  ],
  { stdio: ["pipe", "ignore", "inherit"] },
);
const end = once(encoder, "close");
const click = (name) => page.getByRole("button", { name, exact: true }).click();

let caption = "",
  running = true,
  frames = 0,
  error;
async function record() {
  while (running) {
    const before = Date.now();
    const frame = await page.screenshot({ type: "jpeg", quality: 92 });
    if (!encoder.stdin.write(frame)) await once(encoder.stdin, "drain");
    frames++;
    await delay(Math.max(0, 100 - Date.now() + before));
  }
}
async function describe(message, seconds = 4) {
  caption = message;
  await page.evaluate((text) => {
    const bar = document.querySelector("#caption");
    if (!bar.matches(":popover-open")) bar.showPopover();
    bar.textContent = text;
  }, caption);
  const start = frames;
  for (let i = 0; frames - start < seconds * 10; i++) {
    if (error) throw error;
    if (i > 300) throw Error("capture timed out");
    await delay(80);
  }
}
async function point(sel) {
  const el = page.locator(sel);
  await el.evaluate((e) => {
    e.style.outline = "2px solid #124aaf";
    e.style.outlineOffset = "4px";
  });
  await delay(550);
  await el.evaluate((e) => {
    e.style.outline = "";
    e.style.outlineOffset = "";
  });
  await el.click();
}
let capture;
try {
  await page.goto("http://127.0.0.1:" + (process.env.POSTERIOR_PORT || "8729"));
  await page.waitForSelector("#qty", { timeout: 90000 });
  const state = await page.evaluate(() =>
    fetch("/api/state").then((x) => x.json()),
  );
  if (state.trades.length || state.report)
    throw Error("Begin with an empty demo round");
  await page.evaluate(() => {
    const e = document.createElement("div");
    e.id = "caption";
    e.popover = "manual";
    e.style.cssText =
      "position:fixed;inset:auto 0 0;margin:0;width:100%;height:90px;display:grid;place-items:center;background:#172236;color:#ffffff;font:550 25px -apple-system,sans-serif;border:0;pointer-events:none";
    document.body.append(e);
    e.showPopover();
  });
  await page.screenshot({ path: "dist/markets.png" });
  capture = record().catch((e) => {
    error = e;
  });
  await describe(
    "Both traders put Argentina at 49%. They disagree about how much Messi matters.",
    4,
  );
  await point('[data-action="price:1-2:1:0"]');
  await describe(
    "If Messi is on the bench, the market gives Argentina a 25% chance.",
    3,
  );
  await point('[data-action="price:1-2:0:0"]');
  await describe(
    "If he starts, the midpoint is 65%. You put it at 75% and can buy at 66%.",
    5,
  );
  await point("[data-action=buy]");
  await page.getByText("90 available", { exact: true }).waitFor();
  await describe(
    "Ten YES claims cost 6.6 shares of “Messi starts.” The book now has 90 left.",
    4,
  );
  await point("[data-page=positions]");
  await describe(
    "The stake is worth 3.96 before fees. A winning goal from the bench pays zero.",
    4,
  );
  await point("[data-page=subnet]");
  await describe(
    "Four miners funded orders. UID 1 asked for 12. Its cheapest replacement asks for 20.",
    5,
  );
  await point("[data-action=close]");
  await click("Confirm");
  await page.getByText("Verified target weights").waitFor();
  await describe(
    "Two validators independently read the contract’s orders, fills and remaining inventory.",
    4,
  );
  await describe(
    "UIDs 1 and 3 receive 20 weight units each. The owner key gets the remaining 60.",
    4,
  );
  await point("[data-action=resolve]");
  await click("Redeem");
  await page.getByText("1 trade").waitFor();
  await describe(
    "Set both outcomes to YES on the local chain. The trader redeems ten units.",
    4,
  );
  await point("[data-page=reference]");
  await page.getByText(/Bittensor Testnet/).waitFor();
  await page.getByText("8710423-0007", { exact: true }).waitFor();
  if (await page.getByText("Pending reveal", { exact: true }).count())
    throw Error("missing second row");
  await describe(
    "Subnet 754 recorded two weight rows. UID 0 submitted the football round and UID 5 the Polymarket round.",
    6,
  );
  await describe(
    "GPT-4.1 mini proposed pairs from Polymarket. The exchange selected three across different sectors.",
    5,
  );
  await point("[data-action=enter]");
  await describe(
    "This time, miners submit signed offers before tying up capital.",
    3,
  );
  await click("Start round");
  await page.waitForSelector(".condition");
  await point("[data-page=subnet]");
  await page.getByText("Signed requests").waitFor();
  await describe(
    "Each miner can fund one market. UID 3 is the cheapest supplier of both winning books.",
    5,
  );
  await describe(
    "UID 1 takes GPU rentals. That frees UID 3 to supply the more valuable political market.",
    5,
  );
  await point("[data-page=markets]");
  await point('[data-action="pick:3-4"]');
  await describe(
    "Trade January’s H200 rental price conditional on December’s B300 price.",
    4,
  );
  await point('[data-action="price:3-4:0:0"]');
  await point("[data-action=buy]");
  await page.getByText("90 available", { exact: true }).waitFor();
  await describe(
    "Ten claims at 13.38% cost 1.338 shares of the December condition.",
    4,
  );
  await point("[data-action=close]");
  await click("Confirm");
  await page.getByText("Verified target weights").waitFor();
  await page
    .getByText("Verified target weights")
    .evaluate((el) => el.scrollIntoView({ block: "center" }));
  await describe(
    "Removing UID 1 costs 3.715 in surplus. Add its request of 9.760 to obtain 13.475.",
    5,
  );
  await page.locator("details summary").first().click();
  await page.locator("footer").evaluate((el) => el.scrollIntoView());
  await describe(
    "Both signatures and the underlying orders are available in the round ledger.",
    4,
  );
  running = false;
  await capture;
  await click("Resolve events");
  await click("Redeem");
  await page.getByText("1 trade", { exact: true }).waitFor();
  await click("New round");
  await click("Confirm");
  await page.waitForSelector("#qty", { timeout: 90000 });
} finally {
  running = false;
  if (capture) await capture;
  encoder.stdin.end();
  await browser.close();
  const [code] = await end;
  if (code !== 0) throw Error("encoder failed");
}

renameSync("dist/walkthrough.mp4", "demo/posterior.mp4");
renameSync("dist/markets.png", "demo/markets.png");
for (const f of ["markets.png", "posterior.mp4"])
  copyFileSync("demo/" + f, "docs/" + f);
