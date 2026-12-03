import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const routes = [
  { path: "/", name: "Overview", file: "overview" },
  { path: "/activity/", name: "Live Activity", file: "activity" },
  { path: "/detection/", name: "Detection Intelligence", file: "detection" },
  { path: "/incidents/", name: "Incidents", file: "incidents" },
  { path: "/benchmarks/", name: "Benchmark Laboratory", file: "benchmarks" },
  { path: "/diagnostics/", name: "System Diagnostics", file: "diagnostics" },
];

test("benchmark results paginate and filter", async ({ page }) => {
  await page.addInitScript(() => {
    const results = Array.from({length: 55}, (_, index) => ({name: `Measure ${index}`, value: index,
      unit: "sessions", scope: "test detector", provenance: index < 30 ? "test dataset A" : "test dataset B"}));
    const unavailable = async () => { throw new Error("Synthetic unavailable resource"); };
    Object.defineProperty(window, "aegisFS", {value: {
      getMonitoringStatus: unavailable, getLatestAssessment: unavailable, getEvents: unavailable,
      getIncidents: unavailable, getStatus: unavailable,
      getBenchmarks: async () => ({schema_version: 1, request_id: "00000000-0000-4000-8000-000000000001",
        data: {schema_version: 1, availability: "current", results, reason: null}}),
      subscribeToTelemetry: (callback: (status: {state: "connected"; generation: number}) => void) => { callback({state: "connected", generation: 1}); return () => {}; },
    }});
  });
  await page.setViewportSize({width: 1024, height: 768});
  await page.goto("/benchmarks/");
  await expect(page.getByText("Showing 1–25 of 55 results")).toBeVisible();
  await expect(page.getByRole("cell", {name: "Measure 24", exact: true})).toBeVisible();
  await expect(page.getByRole("cell", {name: "Measure 25", exact: true})).toHaveCount(0);
  await expect(page.getByRole("button", {name: "Previous benchmark page"})).toBeDisabled();
  await page.getByRole("button", {name: "Next benchmark page"}).click();
  await expect(page.getByText("Showing 26–50 of 55 results")).toBeVisible();
  await page.getByRole("button", {name: "Next benchmark page"}).click();
  await expect(page.getByRole("cell", {name: "Measure 54", exact: true})).toBeVisible();
  await expect(page.getByRole("button", {name: "Next benchmark page"})).toBeDisabled();
  await page.getByLabel("Filter benchmark dataset").selectOption({label: "test dataset A"});
  await expect(page.getByText("Showing 1–25 of 30 results")).toBeVisible();
  await page.getByRole("button", {name: "Next benchmark page"}).click();
  await expect(page.getByRole("cell", {name: "Measure 29", exact: true})).toBeVisible();
  await expect(page.getByRole("cell", {name: "Measure 30", exact: true})).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)).toBe(false);
});

const sizes = [
  { width: 1024, height: 768 },
  { width: 1280, height: 800 },
  { width: 1366, height: 768 },
  { width: 1440, height: 900 },
  { width: 1920, height: 1080 },
];

test("navigation and disconnected runtime remain honest", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
  await page.goto("/");
  for (const route of routes) {
    await page.getByRole("link", { name: route.name, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(route.path === "/" ? "/$" : `${route.path}?$`));
    await expect(page.getByRole("heading", { name: route.name, exact: true }).first()).toBeVisible();
    await expect(page.getByText(/disconnected|unavailable|not available/i).first()).toBeVisible();
    await expect(page.getByText(/threats blocked|confirmed damaged files|ransomware confidence/i)).toHaveCount(0);
  }
  expect(errors).toEqual([]);
});

test("keyboard navigation exposes a visible focus indicator", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  const focused = page.locator(":focus-visible");
  await expect(focused).toBeVisible();
  await expect(focused).toHaveAccessibleName(/.+/);
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeVisible();
});

test("local controls work and unavailable actions stay disabled", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/activity/");
  await page.getByRole("textbox", { name: "Search path or root ID" }).fill("example");
  await page.getByLabel("Filter operation").selectOption("modify");
  await expect(page.getByText("Events unavailable")).toBeVisible();
  await expect(page.getByRole("button", { name: "Previous event page" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Next event page" })).toBeDisabled();
  await page.goto("/incidents/");
  await expect(page.getByRole("button", { name: "Export JSON" })).toBeDisabled();
  await expect(page.getByText(/Automated containment, process termination, backup and recovery are not supported/i)).toBeVisible();
  await page.getByRole("button", { name: "Collapse sidebar" }).click();
  await expect(page.getByRole("button", { name: "Expand sidebar" })).toBeVisible();
  await page.getByRole("button", { name: "Expand sidebar" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("link", { name: "Live Activity", exact: true })).toBeVisible();
});

test("routes fit desktop and compact application windows", async ({ page }) => {
  test.setTimeout(180_000);
  const directory = path.resolve("screenshots");
  await mkdir(directory, { recursive: true });
  for (const size of sizes) {
    await page.setViewportSize(size);
    for (const route of routes) {
      await page.goto(route.path);
      await expect(page.getByRole("heading", { name: route.name, exact: true }).first()).toBeVisible();
      await expect(page.getByRole("navigation", { name: "Primary navigation" }).getByRole("link", { name: route.name, exact: true })).toBeVisible();
      const overflow = await page.evaluate(() => ({
        document: document.documentElement.scrollWidth,
        viewport: document.documentElement.clientWidth,
      }));
      expect(overflow.document, `${route.path} at ${size.width}px`).toBeLessThanOrEqual(overflow.viewport);
      await page.screenshot({ path: path.join(directory, `${route.file}-${size.width}x${size.height}.png`), fullPage: true, animations: "disabled", caret: "initial" });
    }
  }
});
