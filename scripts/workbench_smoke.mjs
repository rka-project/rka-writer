// Optional end-to-end check. Uses a fresh private library and fictional data.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm } from "node:fs/promises";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(import.meta.url)("playwright");
const root = fileURLToPath(new URL("../", import.meta.url));
const library = await mkdtemp(join(tmpdir(), "writer-test-"));
const errors = [],
  external = [];
let server, browser;

async function start() {
  server = spawn(
    process.env.PYTHON || "python3",
    [
      "-B",
      "-m",
      "rka_writer.workbench",
      "--library",
      library,
      "--port",
      "0",
      "--core",
      "http://127.0.0.1:1",
    ],
    { cwd: root, stdio: ["ignore", "pipe", "inherit"] },
  );
  const output = createInterface({ input: server.stdout });
  const address = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Writer start timed out")), 15000);
    const fail = () => {
      clearTimeout(timer);
      reject(new Error("Writer failed to start"));
    };
    server.once("exit", fail);
    server.once("error", fail);
    output.on("line", (line) => {
      const match = line.match(/http:\/\/127\.0\.0\.1:[0-9]+\//);
      if (match) {
        server.off("exit", fail);
        clearTimeout(timer);
        resolve(match[0]);
      }
    });
  });
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  page.setDefaultTimeout(7000);
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/*", (route) => {
    const url = route.request().url();
    if (url.startsWith(address)) return route.continue();
    external.push(url);
    return route.abort();
  });
  await page.goto(address);
  await page.locator("main").getByText("Core offline", { exact: true }).waitFor();
  return page;
}

async function stop() {
  if (!server || !server.pid || server.exitCode !== null || server.signalCode) return;
  const ended = once(server, "exit");
  server.kill("SIGINT");
  await ended;
}

const click = (area, name) => area.getByRole("button", { name, exact: true }).click();
const visible = (area, text) => area.getByText(text, { exact: true }).first().waitFor();
const fits = async (page) =>
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);

try {
  browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROME_PATH || undefined,
  });
  const page = await start();
  const main = page.locator("main"),
    nav = page.locator("#rail"),
    dialog = page.locator("dialog[open]"),
    side = page.locator("#detail");
  const fill = (label, value) => dialog.getByLabel(label, { exact: true }).fill(value);
  const save = async () => {
    await click(dialog, "Save change");
    await dialog.waitFor({ state: "hidden" });
  };
  await click(main, "Try the example");
  await visible(main, "Central research question");
  await click(nav, "Outline");
  await main.locator('[data-ref="paragraph:comparison"]').click();
  await click(nav, "Trace");
  await page.locator("svg.connections path").nth(2).waitFor({ state: "attached" });
  await click(side, "Discuss");
  await fill("Message", "把段落目的改成解释两个排序的差异。");
  await click(dialog, "Add to discussion");
  await click(side, "Review proposal");
  await visible(dialog, "解释两个排序的差异。");
  await visible(main, "Explain the reversal.");
  await save();
  await visible(main, "解释两个排序的差异。");
  await click(nav, "Narratives");
  await click(main, "New narrative");
  await fill("Name this alternative", "Alternative ending");
  await click(dialog, "Create alternative");
  await visible(main, "Central research question");
  await click(nav, "Outline");
  await click(main, "Paste outline");
  const outline =
    "# Evaluation | Test the interpretation\n- Specify the sample | Who is counted? | Each visitor counts once.\n  - Introduce the unit of analysis.";
  await fill("Outline text", outline);
  await click(dialog, "Review outline");
  await visible(dialog, "Specify the sample");
  await click(dialog, "Back");
  assert.equal(await dialog.getByLabel("Outline text").inputValue(), outline);
  await click(dialog, "Review outline");
  await save();
  await visible(main, "Introduce the unit of analysis.");
  const branch = await page.getByLabel("Narrative", { exact: true }).inputValue();
  assert.notEqual(branch, "main");
  await page.getByLabel("Narrative", { exact: true }).selectOption("main");
  await page.waitForURL(/\/main\/outline\//);
  assert.equal(await main.getByText("Introduce the unit of analysis.").count(), 0);
  await click(nav, "Narratives");
  await click(main, "Compare");
  await visible(dialog, "Compare plans");
  await click(dialog, "Review adoption");
  await fill("Decision rationale", "Readers need the counting rule.");
  await click(dialog, "Adopt as Main");
  await dialog.waitFor({ state: "hidden" });
  await click(main, "Archive");
  await fill("Reason (optional)", "The example is now in Main.");
  await click(dialog, "Archive");
  await main.getByText("Archived narratives (1)").click();
  await visible(main, "The example is now in Main.");
  assert.equal(await page.getByLabel("Narrative", { exact: true }).locator("option").count(), 1);
  await click(main, "Restore");
  await click(dialog, "Restore");
  await dialog.waitFor({ state: "hidden" });
  await click(nav, "Technical review");
  await click(main, "Create snapshot");
  await visible(main, "Current snapshot");
  await click(main, "Review selected");
  await fill("Researcher", "Fictional tester");
  await fill("Reason", "Checked the question.");
  await click(dialog, "Confirm meaning");
  await visible(main, "Confirmed");
  await fits(page);
  await page.close();
  await stop();

  const next = await start();
  const rail = next.locator("#rail"),
    body = next.locator("main");
  await click(body, "Open example");
  await visible(body, "Central research question");
  assert.equal(await next.getByLabel("Narrative", { exact: true }).locator("option").count(), 2);
  await click(rail, "Discussion");
  await visible(body, "把段落目的改成解释两个排序的差异。");
  await click(rail, "Technical review");
  await visible(body, "Confirmed");
  // Rehearse a one-claim revision in a separate narrative. The recorded
  // command must leave all untouched defaults (including evidence) alone.
  const revision = next.locator("dialog[open]");
  await click(rail, "Argument");
  await body.locator('[data-ref="claim:audit"]').first().click();
  await click(rail, "Trace");
  await click(body, "Edit");
  await revision.getByLabel("Scope", { exact: true }).fill("Only the pilot week.");
  const edit = next.waitForRequest((request) => request.url().endsWith("/api/change"));
  await click(revision, "Review change");
  assert.deepEqual((await edit).postDataJSON().cmd.values, { condition: "Only the pilot week." });
  await visible(revision, "Scope of this change");
  await visible(revision, "Review without rewriting (1)");
  await click(revision, "Back");
  assert.equal(
    await revision.getByLabel("Scope", { exact: true }).inputValue(),
    "Only the pilot week.",
  );
  await click(revision, "Review change");
  await revision.getByLabel("Save to", { exact: true }).selectOption("new");
  await revision.getByLabel("Name this alternative", { exact: true }).fill("One week");
  await click(revision, "Save alternative");
  await next.waitForURL(/branch-.*\/trace\//);
  await click(rail, "History");
  await body.getByRole("button", { name: "Change report", exact: true }).first().click();
  await visible(revision, "Saved scope");
  await visible(revision, "Only the pilot week.");
  await revision.getByText("Verification details", { exact: true }).click();
  await visible(revision, "Saved plan");
  await click(revision, "Close");
  await next.getByLabel("Narrative", { exact: true }).selectOption("main");
  await next.waitForURL(/\/main\/history\//);
  await click(rail, "Argument");
  await visible(body, "before counting visits");
  assert.equal(await body.getByText("Only the pilot week.").count(), 0);
  await body.locator('[data-ref="claim:audit"]').first().click();
  await click(rail, "Trace");
  await click(body, "Discuss");
  await revision.getByLabel("Entry type").selectOption("collaborator");
  await revision.getByLabel("Author or source").fill("Coauthor");
  await revision.getByLabel("Message").fill("Can we shorten the counting example?");
  await click(revision, "Add to discussion");
  const inspector = next.locator("#detail");
  await click(inspector, "Respond to feedback");
  await revision.getByLabel("Response", { exact: true }).selectOption("keep");
  await revision.getByLabel("Researcher", { exact: true }).fill("Test author");
  await revision.getByLabel("Reason or open question").fill("Readers need the example.");
  await click(revision, "Record response");
  await visible(inspector, "Keep as written");
  await click(inspector, "Revisit response");
  await revision.getByLabel("Response", { exact: true }).selectOption("discuss");
  await revision.getByLabel("Where should this be addressed?").selectOption("claim:rank");
  await revision.getByLabel("Researcher", { exact: true }).fill("Test author");
  await revision.getByLabel("Reason or open question").fill("Check the comparison first.");
  await click(revision, "Record response");
  await visible(inspector, "Discuss technical meaning");
  await click(inspector, "Propose an edit");
  await revision.getByLabel("Scope", { exact: true }).fill("For these two routes only.");
  await click(revision, "Review change");
  await visible(revision, "Review without rewriting (2)");
  await click(revision, "Close");
  await click(rail, "Discussion");
  await visible(
    body.locator(".entry").filter({ hasText: "Collaborator feedback" }),
    "Can we shorten the counting example?",
  );
  await click(rail, "Outline");
  await visible(body, "解释两个排序的差异。");
  await visible(body, "Introduce the unit of analysis.");
  await next.setViewportSize({ width: 390, height: 844 });
  await fits(next);
  await body.locator('[data-ref="paragraph:comparison"]').click();
  await visible(next.locator("#detail"), "解释两个排序的差异。");
  await fits(next);
  await next.setViewportSize({ width: 1300, height: 900 });
  await click(rail, "New paper");
  await revision.getByLabel("Paper name").fill("Pilot review");
  await revision.getByLabel("Central research question").fill("Who was included?");
  await revision.getByText("Working from an earlier version?").click();
  await revision.getByLabel("Document", { exact: true }).fill("Archived plan");
  await revision.getByLabel("Document date", { exact: true }).fill("2026-04-16");
  await click(revision, "Create paper");
  await visible(body, "Archived plan");
  await visible(body, "Date unknown");
  await click(rail, "Trace");
  await click(body, "Edit");
  await revision.getByLabel("Intended reader", { exact: true }).fill("City planner");
  await click(revision, "Review change");
  assert.equal(await revision.getByLabel("Save to").inputValue(), "new");
  await click(revision, "Close");
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
  console.log("Passed offline browser walkthrough and process restart.");
} finally {
  try {
    await browser?.close();
  } finally {
    await stop();
    await rm(library, { recursive: true, force: true });
  }
}
