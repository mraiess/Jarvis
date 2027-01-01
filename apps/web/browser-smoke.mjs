// Isolate the test even when a developer has a configured checkout or a running server.
import { chromium } from "playwright";
import { AxeBuilder } from "@axe-core/playwright";
import { spawn, spawnSync } from "node:child_process";
import {
  mkdir,
  writeFile,
  readFile,
  readdir,
  mkdtemp,
  rm,
} from "node:fs/promises";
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
const project = join(dir, "Studio"),
  output = join(dir, "Reports");
await mkdir(project);
await mkdir(output);
await writeFile(join(project, "README.md"), "# Studio\n[Guide](setup.md)");
await writeFile(
  join(project, "app.py"),
  "# FIXME: handle missing configuration",
);
await writeFile(join(project, "studio.json"), "{");
const imports = join(dir, "Imports");
await mkdir(imports);
await writeFile(
  join(imports, "calendar.json"),
  JSON.stringify({
    items: [{ start: { date: "2027-01-11" }, summary: "Studio design review" }],
  }),
);
const env = {
  ...process.env,
  JARVIS_AGENT_PROJECTS: project,
  JARVIS_AGENT_IMPORTS: imports,
  JARVIS_OFFICIAL_PAGES: "",
  JARVIS_PUBLIC_REPO: "",
  JARVIS_AGENT_OUTPUTS: output,
  PYTHONPATH: join(repo, "apps/api"),
  JARVIS_PASSWORD: password,
  JARVIS_LOCAL_VOICE: "1",
  JARVIS_GEMINI_LIVE: "0",
  JARVIS_PASSWORD_HASH: "",
  JARVIS_DB: join(dir, "test.sqlite"),
  JARVIS_KEY_DIR: join(dir, "vault"),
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
  browser = await chromium.launch({
    executablePath,
    headless: true,
    args: [
      "--enable-unsafe-swiftshader",
      "--use-angle=swiftshader",
      "--use-fake-device-for-media-stream",
      "--use-fake-ui-for-media-stream",
    ],
  });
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
    const link = page.getByRole("link", {
      name: name === "Approvals" ? /^Approvals( ?[0-9]+)?$/ : name,
      exact: true,
    });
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
    if (name !== "commands") assert.match(tree, /heading .*level=1/);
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
  await btn("Skip · Use offline").waitFor();
  await check("setup");
  await page.setViewportSize({ width: 360, height: 810 });
  assert(
    await page
      .locator("dialog")
      .evaluate((d) => d.scrollWidth <= d.clientWidth),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await btn("Skip · Use offline").click();
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  const originalSystem = await context.request.get(url + "/api/v1/system");
  assert(originalSystem.ok());
  const systemFixture = await originalSystem.json();
  assert.equal(systemFixture.local_voice, true);
  const disabledMic = (route) =>
    route.fulfill({ json: { ...systemFixture, local_voice: false } });
  await page.route("**/api/v1/system*", disabledMic);
  await page.reload();
  await text("Online").waitFor();
  assert.equal(await page.getByRole("dialog").count(), 0);
  await page.getByRole("img", { name: "Assistant idle" }).waitFor();
  assert(await btn("Mic off · start with make run-voice").isDisabled());
  await check("workspace");
  await page.unroute("**/api/v1/system*", disabledMic);
  await page.keyboard.press("Control+b");
  assert.equal(
    await btn("Toggle navigation").getAttribute("aria-pressed"),
    "true",
  );
  await page.keyboard.press("Control+i");
  assert.equal(await page.locator(".context").count(), 0);
  await check("compact");
  await btn("Toggle navigation").click();
  await btn("Toggle context").click();
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Find a command" }).waitFor();
  await check("commands");
  await page.keyboard.press("Escape");
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Find a command" }).fill("go to");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await page.getByRole("heading", { name: "Overview", level: 1 }).waitFor();
  await page.keyboard.press("Control+1");
  await page.getByRole("heading", { name: "Chat", level: 1 }).waitFor();
  await page.keyboard.press("Control+/");
  assert(
    await field("Message").evaluate((el) => document.activeElement === el),
  );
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
  await page.locator(".health").getByText("Offline", { exact: true }).waitFor();
  await context.setOffline(false);
  await navigate("Chat");
  await page.getByRole("img", { name: "Assistant error" }).waitFor();
  assert(await btn("Send").isDisabled());
  await check("offline");
  await navigate("Overview");
  await btn("Retry").click();
  await page
    .locator(".health")
    .getByText("Connected", { exact: true })
    .waitFor();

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
  await btn("Manage integrations").click();
  await btn("Continue").click();
  const secret = randomUUID();
  await field("Gemini API key").fill(secret);
  await btn("Save key").click();
  assert(await btn("Test connection").isDisabled());
  assert(
    !(await page.evaluate(
      (s) => JSON.stringify([localStorage, sessionStorage]).includes(s),
      secret,
    )),
  );
  // Intercept both enroll endpoints. The UI never contacts a real model.
  const config = await (
    await context.request.get(url + "/api/v1/integrations")
  ).json();
  const fake = { ...config, result: "verified", verified: [config.model] };
  let probes = 0;
  await page.route("**/api/v1/integrations/test", async (route) => {
    probes++;
    await route.fulfill({
      json: probes === 1 ? { ...config, result: "unauthorized" } : fake,
    });
  });
  await page.route("**/api/v1/integrations/finish", async (route) => {
    assert.equal(route.request().postDataJSON().rpd, 3);
    await route.fulfill({ json: { ...fake, state: "active" } });
  });
  await page.locator("dialog input[type=checkbox]").check();
  await btn("Test connection").click();
  await page.getByText(/Invalid API key/).waitFor();
  await page.locator("dialog input[type=checkbox]").check();
  await btn("Test connection").click();
  await page.getByText(/eligibility is unverified/).waitFor();
  await btn("Continue").click();
  await field("Requests/day").fill("3");
  await btn("Continue").click();
  await btn("Enter JARVIS").click();
  assert.equal(probes, 2);
  await btn("Manage integrations").click();
  await page.keyboard.press("Escape");
  await btn("Manage integrations").click();
  await btn("Continue").click();

  await btn("Remove key").click();
  await btn("Confirm removal").click();
  await btn("Save key").waitFor();
  await btn("Cancel").click();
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
  await page.locator(".device").getByText("Offline", { exact: true }).waitFor();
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
      "Cortex",
      "Missions",
      "Chat",
      "Approvals",
      "Settings",
      "Devices",
      "Overview",
    ]) {
      await navigate(view);
      if (width === 390 && view === "Cortex") {
        await page.locator("canvas[data-tier]").waitFor();
        await check("atlas-mobile");
        const tools = await page.locator(".atlasTools").boundingBox();
        assert(tools && tools.y + tools.height < 740);
      }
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
  await page.setViewportSize({ width: 1440, height: 900 });
  await btn("Show voice orb").click();
  await btn("Show conversation").click();
  await page.getByText(/Calendar is disconnected/).waitFor();
  await check("history");
  await page.keyboard.press("Control+j");
  await field("Capture text").fill("Fekkerni demain à 9h workshop");
  await field("Capture text").press("Enter");
  await page
    .getByText(/workshop/)
    .first()
    .waitFor();
  assert(
    await field("Capture text").evaluate((el) => el === document.activeElement),
  );
  await page.keyboard.press("Escape");
  await navigate("Missions");
  await btn("Preview steps").click();
  await btn("Skip step 2").click();
  await btn("Prepare plan").click();
  assert.equal(await page.locator(".panel li").count(), 3);
  await check("rehearsal");
  await btn("Evidence plan").click();
  await field("Mission goal").fill("Review local reminders");
  const choices = page.locator(".mission form select").last();
  await choices.selectOption({ index: 1 });
  await choices.selectOption({ index: 1 });
  await btn("Review local plan").click();
  await btn("Approve local run").click();
  await text("Validated result").waitFor();
  await check("mission");
  await btn("Review a one-time AI question").click();
  await btn("Stay local").click();
  await btn("New mission").click();
  await btn("Project review").click();
  await field("Authorized project").selectOption(project);
  await field("Report folder").selectOption(output);
  await check("agent-compose");
  await btn("Review permissions").click();
  await btn("Approve and run").waitFor();
  await check("agent-approval");
  assert.deepEqual(await readdir(output), []);
  await btn("Approve and run").press("Enter");
  await btn("Pause mission").waitFor();
  await navigate("Chat");
  await navigate("Missions");
  await btn("Pause mission").click();
  await btn("Resume mission").waitFor();
  await btn("Resume mission").click();
  await text("Verified report").waitFor({ timeout: 30000 });
  const files = await readdir(output);
  assert.equal(files.length, 1);
  const markdown = await readFile(join(output, files[0]), "utf8");
  assert.match(markdown, /studio\.json/);
  assert.match(markdown, /Prioritized findings/);
  assert.equal(await field("Markdown preview").textContent(), markdown);
  await check("agent-report");
  await btn("New mission").click();
  await field("Mission source").selectOption("calendar");
  await field("Project objective").fill("Résume le calendrier");
  await field("Report folder").selectOption(output);
  await btn("Review permissions").click();
  await btn("Approve and run").click();
  await text("Verified report").waitFor({ timeout: 20000 });
  assert.match(
    await field("Markdown preview").textContent(),
    /Studio design review/,
  );
  await check("calendar-brief");
  await page.setViewportSize({ width: 360, height: 780 });
  await check("agent-mobile");
  assert(
    await page.evaluate(() => document.documentElement.scrollWidth <= 360),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await navigate("Cortex");
  await page.getByText(/Last verified mission step · publish/).waitFor();
  await btn("New").click();
  await field("Subject").fill("Exhibition");
  await page
    .getByRole("textbox", { name: "Details", exact: true })
    .fill("Prepare the kinetic sculpture");
  await field("Project").fill("Atelier");
  await btn("Save record").click();
  await page.getByRole("heading", { name: "Exhibition" }).waitFor();
  await btn("Edit").click();
  await page
    .getByRole("textbox", { name: "Details", exact: true })
    .fill("Review the kinetic sculpture");
  await btn("Save record").click();
  await text("Review the kinetic sculpture").waitFor();
  const post = async (path, data) => {
    const r = await context.request.post(url + "/api/v1/" + path, {
      data,
      headers: { "X-Jarvis-Request": "1" },
    });
    assert(r.ok(), path + " " + r.status());
    return r.json();
  };
  const records = [];
  const topics = [
    "Exhibition hall",
    "Floor plan",
    "Lighting",
    "Sound installation",
    "Projection",
    "Gallery entrance",
    "Transport",
    "Catalogue",
    "Studio",
  ];
  for (let i = 0; i < 45; i++) {
    records.push(
      (
        await post("cortex", {
          subject: topics[i % 9] + " · " + (1 + Math.floor(i / 9)),
          value:
            i === 0
              ? "Invoice due after delivery"
              : "Review with the design team",
          project: "Atelier",
          kind: [
            "decision",
            "project",
            "note",
            "source",
            "fact",
            "preference",
            "person",
          ][i % 7],
          source: "Studio journal",
        })
      ).id,
    );
    if (i)
      await post("links", {
        src: records[Math.floor((i - 1) / 3)],
        dst: records[i],
        relation: "about",
      });
  }
  await field("Project scope").selectOption("Atelier");
  await field("Search local records").fill("facture");
  await btn("Recall").click();
  await btn("2D").click();
  await page.locator("[data-hit=true]").first().waitFor();
  assert.equal(await page.locator("[data-hit=true]").count(), 4);
  await check("cortex");
  await btn("3D").click();
  const atlas = page.locator("canvas[data-tier]");
  await atlas.waitFor();
  await atlas.focus();
  assert(await btn("Orbit").isDisabled());
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("Home");
  await btn("Pause motion").click();
  await btn("Resume motion").click();
  await check("atlas");
  await btn("Zoom in").click();
  await btn("Reset view").click();
  await btn("List").click();
  await page.locator(".recordList button").first().focus();
  await page.keyboard.press("Enter");
  await btn("Pin").click();
  await btn("Unpin").waitFor();
  await btn("Review deletion").click();
  await page
    .getByRole("heading", { name: "Approvals", exact: true, level: 1 })
    .waitFor();

  await navigate("Chat");
  await field("Message").fill("Summarize my question");
  await btn("Preview").click();
  await btn("Preview exact text").click();
  await text("Local preview only").waitFor();
  await btn("Stay local").click();
  await btn("New thread").click();
  await field("Thread name").fill("Exhibition planning");
  await field("Thread project").fill("Atelier");
  await btn("Create thread").click();
  await btn("Review deletion").waitFor();
  await field("Message").fill("List tasks");
  await btn("Send").click();
  await page.getByText(/Calendar is disconnected/).waitFor();
  await btn("Review deletion").click();
  await btn("Delete thread").click();
  await btn("Review deletion").waitFor({ state: "detached" });
  await field("Message").waitFor();
  const lockResponse = page.waitForResponse(
    (r) => r.url().endsWith("/api/v1/lock") && r.request().method() === "POST",
  );
  await page.keyboard.press("Control+Shift+l");
  assert.equal((await lockResponse).status(), 200);
  assert.equal((await context.request.get(url + "/api/v1/me")).status(), 423);
  await field("Owner password").waitFor();
  await btn("Stop jobs").waitFor();
  assert.equal(await page.locator(".conversation").count(), 0);
  await page.reload();
  const loginResponse = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/v1/auth/login") && r.request().method() === "POST",
  );
  await field("Owner password").fill(password);
  await field("Owner password").press("Enter");
  assert.equal((await loginResponse).status(), 200);
  assert.equal((await context.request.get(url + "/api/v1/me")).status(), 200);
  await field("Message").waitFor();

  // Chromium supplies synthetic samples. Intercept only the capability and
  // decoder here. Generated English phrases exercise the API in test-voice.
  await page.route(
    (url) => url.pathname === "/api/v1/system",
    async (route) => {
      const response = await route.fetch();
      await route.fulfill({
        response,
        json: {
          ...(await response.json()),

          utc_offset_minutes: 777,
        },
      });
    },
  );
  let audioBytes = 0;
  let respond;
  const gate = new Promise((resolve) => {
    respond = resolve;
  });
  await page.route("**/api/v1/voice/query", async (route) => {
    audioBytes = route.request().postDataBuffer().length;
    await gate;
    await route.fulfill({
      status: 422,
      json: { detail: "Synthetic audio rejected" },
    });
  });
  // Exercise speech callbacks without a device, audio playback or network voice.
  await page.addInitScript(() => {
    const synth = new EventTarget();
    const voice = { lang: "en-GB", localService: true };
    synth.getVoices = () => [{ lang: "en-US", localService: false }, voice];
    synth.speak = (utterance) => {
      if (utterance.voice !== voice)
        throw new Error("Non-local speech requested");
      utterance.onstart();
      utterance.onboundary?.({ elapsedTime: 0.3 });
    };
    synth.cancel = () => {};
    Object.defineProperty(window, "speechSynthesis", { value: synth });
    Object.defineProperty(window, "SpeechSynthesisUtterance", {
      value: class {},
    });
  });
  await page.reload();
  await page.locator(".status time").filter({ hasText: "UTC" }).waitFor();
  await btn("Voice session").click();
  await btn("Open local session").click();
  const session = page.getByRole("dialog", { name: "Voice session" });
  await session.getByText("Ready", { exact: true }).waitFor();
  const ptt = btn("Hold to talk");
  await ptt.focus();
  await page.keyboard.down("Space");
  await session.getByText("Listening", { exact: true }).waitFor();
  await check("voice-stream");
  await page.keyboard.up("Space");
  await session
    .getByText(/Worker|I couldn't verify|Voice accepts|Pending local/)
    .waitFor();
  await btn("Mute playback").click();
  await btn("Unmute playback").click();
  await btn("Stop session").click();
  await text("Disconnected").waitFor();
  await btn("Close voice session").click();
  await btn("Read reply aloud").first().click();
  await page.getByRole("img", { name: "Assistant speaking" }).waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("img", { name: "Assistant idle" }).waitFor();
  await btn("Start a local voice query").click();
  await page.getByRole("img", { name: "Assistant listening" }).waitFor();
  await page.keyboard.press("Escape");
  await btn("Start a local voice query").waitFor();
  assert.equal(audioBytes, 0);
  await page.keyboard.down("Alt");
  await page.keyboard.down("Space");
  await btn("Finish voice query").waitFor();
  await wait(650);
  await page.keyboard.up("Space");
  await page.keyboard.up("Alt");
  await page.getByRole("img", { name: "Assistant thinking" }).waitFor();
  respond();
  await text("Synthetic audio rejected").waitFor();
  assert(audioBytes > 0 && audioBytes <= 320000);
  await page.getByRole("img", { name: "Assistant error" }).waitFor();
  await btn("Dismiss voice").click();
  await page.getByRole("img", { name: "Assistant idle" }).waitFor();
  await navigate("Cortex");
  await btn("Synthetic demo").click();
  await text("Synthetic demo · Listening").waitFor();
  await btn("Stop voice").click();
  await text("Interrupted").waitFor();
  await btn("Local mic").click();
  await text("Listening").waitFor();
  await btn("Stop voice").click();
  await field("Search local records").fill("facture");
  await btn("Recall aloud").click();
  await text("Speaking").waitFor();
  await page.keyboard.press("Escape");
  await text("Interrupted").waitFor();
  await page
    .locator("canvas[data-tier]")
    .evaluate((el) => el.dispatchEvent(new Event("webglcontextlost")));
  await page.getByText(/WebGL unavailable/).waitFor();
  await page.setViewportSize({ width: 360, height: 810 });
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
