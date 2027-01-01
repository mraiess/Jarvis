// Isolate the test even when a developer has a configured checkout or a running server.
import { chromium } from "playwright";
import { AxeBuilder } from "@axe-core/playwright";
import { spawn, spawnSync } from "node:child_process";
import { mkdtemp, rm } from "node:fs/promises";
import { existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { randomUUID } from "node:crypto";
import assert from "node:assert/strict";
import { setTimeout as wait } from "node:timers/promises";

const dir = await mkdtemp(join(tmpdir(), "jarvis-browser-"));
const repo = fileURLToPath(new URL("../../", import.meta.url));
const python = join(repo, ".venv/bin/python");
const password = randomUUID();
const env = {
  ...process.env,
  PYTHONPATH: join(repo, "apps/api"),
  JARVIS_PASSWORD: password,
  JARVIS_PASSWORD_HASH: "",
  JARVIS_DB: join(dir, "test.sqlite"),
  JARVIS_SECURE_COOKIE: "false",
};
const executablePath =
  process.env.CHROMIUM_PATH ||
  (existsSync("/usr/bin/chromium") ? "/usr/bin/chromium" : undefined);
function launch(...args) {
  return spawn(python, ["-m", ...args], {
    cwd: dir,
    env,
    stdio: ["ignore", "ignore", "pipe"],
  });
}
async function stop(p) {
  if (!p || p.exitCode !== null || p.signalCode !== null) return;
  const ended = once(p, "exit");
  p.kill();
  const timer = setTimeout(() => p.kill("SIGKILL"), 4500);
  try {
    await ended;
  } finally {
    clearTimeout(timer);
  }
}
const server = launch(
  "uvicorn",
  "jarvis.api:app",
  "--port",
  "0",
  "--host",
  "127.0.0.1",
  "--no-access-log",
);
let worker, browser;
const errors = [];
try {
  const url = await new Promise((ok, fail) => {
    const timeout = setTimeout(
      () => fail(Error("API startup timed out")),
      15000,
    );
    server.once("exit", () => {
      clearTimeout(timeout);
      fail(Error("API exited"));
    });
    server.stderr.on("data", (line) => {
      const match = String(line).match(/http:\/\/127\.0\.0\.1:\d+/);
      if (match) {
        clearTimeout(timeout);
        ok(match[0]);
      }
    });
  });
  worker = launch("jarvis.worker");
  browser = await chromium.launch({ executablePath, headless: true });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
    timezoneId: "Africa/Casablanca",
  });
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  page.on("pageerror", (e) => errors.push(e.message));
  let streamed = false;
  page.on("response", (r) => {
    if (r.url().includes("/events/stream") && r.status() === 200)
      streamed = true;
  });
  const text = (t) => page.getByText(t, { exact: true });
  const btn = (name) => page.getByRole("button", { name, exact: true });
  const field = (name) => page.getByLabel(name, { exact: true });
  async function navigate(name) {
    let link = page.getByRole("link", { name, exact: true });
    if (!(await link.isVisible())) await btn("More").click();
    await link.click();
    await page.getByRole("heading", { name, exact: true, level: 1 }).waitFor();
  }
  async function check(name) {
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    for (const violation of result.violations)
      errors.push([
        name,
        violation.id,
        violation.nodes.map((n) => [n.target, n.failureSummary]),
      ]);
    const tree = await page.locator("body").ariaSnapshot();
    assert.match(tree, /heading .*level=1/);
    if (process.env.JARVIS_SCREENSHOTS)
      await page.screenshot({
        path: resolve(process.env.JARVIS_SCREENSHOTS, name + ".png"),
        fullPage: name !== "mobile" && name !== "chat",
      });
    console.log(name, "— axe findings", result.violations.length);
  }
  await page.goto(url);
  await field("Owner password").waitFor();
  await check("login");
  await page.keyboard.press("Tab");
  assert.equal(
    await field("Owner password").evaluate(
      (el) => el === document.activeElement,
    ),
    true,
  );
  await page.keyboard.type(password);
  await page.keyboard.press("Enter");
  await text("Online").waitFor();
  await btn("Stop jobs").click();
  await btn("Resume jobs").waitFor();
  await field("Message").fill("Remind me in 1 second to review my notes");
  await field("Message").press("Enter");
  await page.getByText(/Reminder created for/).waitFor();
  await stop(worker);
  await navigate("Tasks");
  await text("review my notes").waitFor();
  await field("Reminder title").fill("Prepare for class");
  await field("Local date and time").fill("2035-05-14T09:30:00");
  await page.getByRole("combobox", { name: "Repeat" }).selectOption("86400");
  await btn("Create reminder").click();
  await text("Prepare for class").waitFor();
  await navigate("Overview");
  await text("Prepare for class")
    .locator("xpath=ancestor::article")
    .getByRole("button", { name: "Reschedule" })
    .click();
  await field("Reminder title").fill("Prepare for class (edited)");
  await btn("Save schedule").click();
  await text("Prepare for class (edited)").waitFor();
  await btn("Resume jobs").click();
  await btn("Stop jobs").waitFor();
  await navigate("Activity");
  await wait(1150);
  assert.equal(await text("Delivered locally · mock").count(), 0);
  worker = launch("jarvis.worker");
  await text("Delivered locally · mock").waitFor({ timeout: 6000 });
  assert(streamed);
  await stop(worker);
  worker = launch("jarvis.worker");
  await navigate("Overview");
  await check("overview");
  await context.setOffline(true);
  await page.getByText(/Offline. Showing/).waitFor({ timeout: 17000 });
  await text("Offline").waitFor();
  await context.setOffline(false);
  await btn("Retry").click();
  await text("Connected").waitFor();

  await navigate("Tasks");
  await btn("Cancel").click();
  await text("cancelled").waitFor();
  await check("tasks");
  await navigate("Overview");
  await field("Message").fill("Remember Study: Draft only");
  await field("Message").press("Enter");
  await text("Review memory draft").waitFor();
  await btn("Discard draft").click();
  await text("New memory").waitFor();
  assert.equal(await field("Subject").inputValue(), "");
  await navigate("Chat");
  await field("Message").fill("Remember Course: Math");
  await btn("Send").click();
  await text("Review memory draft").waitFor();
  assert.equal(await field("Subject").inputValue(), "Course");
  assert.equal(
    await page.getByRole("textbox", { name: "Fact", exact: true }).inputValue(),
    "Math",
  );
  await btn("Save memory").click();
  await text("Math").waitFor();
  await navigate("Chat");
  assert.equal(await page.getByText(/Remember Course: Math/).count(), 0);
  await field("Message").fill("Recall Course");
  await btn("Send").click();
  await text("Math").waitFor();
  assert.equal(await field("Search memory").inputValue(), "Course");
  // Select the fact immediately after the editor mounts. A deferred autofocus
  // used to steal this selection before the browser inserted the new value.
  await page.evaluate(() => {
    const old = document.querySelector('textarea[name="value"]');
    const observer = new MutationObserver(() => {
      const next = document.querySelector('textarea[name="value"]');
      if (next && next !== old) {
        observer.disconnect();
        next.focus();
        next.select();
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
  });
  await btn("Edit").click();
  await page.getByRole("heading", { name: "Edit memory" }).waitFor();
  const fact = page.getByRole("textbox", { name: "Fact", exact: true });
  assert.equal(await fact.inputValue(), "Math");
  await page.evaluate(() => new Promise(requestAnimationFrame));
  assert(await fact.evaluate((el) => el === document.activeElement));
  await page.keyboard.insertText("Physics");
  assert.equal(await fact.inputValue(), "Physics");
  const edited = page.waitForResponse(
    (response) =>
      response.request().method() === "PATCH" &&
      response.url().includes("/api/v1/memory/"),
  );
  await btn("Save memory").click();
  const patch = await edited;
  assert.equal(patch.status(), 200);
  const payload = patch.request().postDataJSON();
  assert.equal(payload.subject, "Course");
  assert.equal(payload.value, "Physics");
  await page
    .locator("article.memory")
    .getByText("Physics", { exact: true })
    .waitFor();
  const persisted = await context.request.get(url + "/api/v1/memory");
  assert.equal((await persisted.json())[0].value, "Physics");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export JSON" }).click();
  assert.equal((await download).suggestedFilename(), "jarvis-memory.json");
  await btn("Forget").click();
  await btn("Deny").waitFor();
  await check("approvals");
  await btn("Deny").click();
  await text("No pending approvals").waitFor();
  await navigate("Memory");
  await text("Physics").waitFor();
  await btn("Forget").click();
  await btn("Approve deletion").click();
  await text("No pending approvals").waitFor();
  await navigate("Memory");
  assert.equal(await text("Physics").count(), 0);
  await navigate("Settings");
  await page.getByText(/No diagnostic has run/).waitFor();
  await check("settings");
  await navigate("Devices");
  await text("No devices paired").waitFor();
  await field("Device label").fill("Study laptop");
  await btn("Create pairing code").click();
  const code = await field("Single-use code").inputValue();
  const deviceEnv = { ...env, JARVIS_PORT: new URL(url).port };
  const claim = spawnSync(
    python,
    [
      "-c",
      "import os,sys; from jarvis.device_client import pair; print(pair(int(os.environ['JARVIS_PORT']),sys.stdin.read()))",
    ],
    { cwd: dir, env: deviceEnv, input: code, encoding: "utf8" },
  );
  assert.equal(claim.status, 0);
  await text("Compare fingerprints").waitFor();
  assert.equal(
    await page.locator(".device .print").innerText(),
    claim.stdout.trim(),
  );
  assert.equal(await field("Single-use code").count(), 0);
  await btn("Fingerprints match").click();
  await text("Offline").waitFor();
  const report = () =>
    spawnSync(python, ["-m", "jarvis.device_client", "once"], {
      cwd: dir,
      env: deviceEnv,
    });
  assert.equal(report().status, 0);
  await page.locator(".device").getByText("Online", { exact: true }).waitFor();
  await check("devices");
  await page.setViewportSize({ width: 360, height: 810 });
  await page.getByText("Device fingerprint", { exact: true }).click();
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await btn("Revoke device").click();
  await btn("Keep device").click();
  await btn("Revoke device").click();
  await btn("Confirm revocation").click();
  await text("No devices paired").waitFor();
  assert.equal(report().status, 1);
  await page.setViewportSize({ width: 1440, height: 900 });
  await navigate("Activity");
  assert.equal(await text("Delivered locally · mock").count(), 1);
  await text("Reminder cancelled").waitFor();
  await navigate("Overview");
  for (const width of [768, 390, 360]) {
    await page.setViewportSize({ width, height: 810 });
    for (const view of [
      "Tasks",
      "Memory",
      "Chat",
      "Approvals",
      "Settings",
      "Devices",
      "Overview",
    ]) {
      await navigate(view);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        view + " overflow at " + width,
      );
    }
    if (width === 390) await check("mobile");
  }
  await navigate("Chat");
  await field("Message").fill("chno 3ndi lyoma?");
  await btn("Send").click();
  await page.getByText(/Calendar is disconnected/).waitFor();
  await check("chat");
  await btn("More").click();
  await btn("Sign out").click();
  await field("Owner password").waitFor();
  await page.reload();
  await field("Owner password").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Passed: keyboard login, stream, restart, one delivery, cancellation, memory, approvals, device pairing and revocation, responsive views and logout",
  );
} finally {
  await browser?.close();
  await stop(worker);
  await stop(server);
  await rm(dir, { recursive: true, force: true });
}
