import { expect, test } from "@playwright/test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Workspace } from "../components/workspace";
import type { AppSnapshot, FileEvent } from "../lib/domain";
import { disconnectedSnapshot } from "../lib/transport";

// Synthetic presentation inputs live only in the test tree, never in runtime code.
const longPath = `${"nested-segment/".repeat(24)}observation.txt`;
const events: FileEvent[] = Array.from({ length: 60 }, (_, index) => ({
  event_id: `fixture-${index}`, root_id: "fixture-root", session_id: "fixture-session",
  observed_at: "2026-01-01T00:00:00Z", operation: "modify", relative_path: index === 0 ? longPath : `file-${index}.txt`,
  destination_path: null, is_directory: false, source: "synthetic-test", source_sequence: index,
}));
const fixture: AppSnapshot = {
  ...disconnectedSnapshot,
  monitoring: { state: "ready", data: { state: "degraded", registered_roots: 1, dropped_events: 3, processing_failures: 0, queue_depth: 2, queue_capacity: 100, degraded_reasons: ["Synthetic test queue loss"] } },
  events: { state: "ready", data: { items: events, limit: 60, offset: 0 } },
  incidents: { state: "ready", data: { items: [{ incident_id: "fixture-incident", root_id: "fixture-root", session_id: "fixture-session", first_observed: "2026-01-01T00:00:00Z", latest_observed: "2026-01-01T00:01:00Z", severity: "high", status: "open", affected_paths: [longPath], quality: "degraded", evidence_completeness: "partial", limitations: ["Synthetic test limitation"], references_truncated: false }], limit: 25, offset: 0 } },
  diagnostics: { state: "ready", data: { backend: "Connected", database: "Available", detection_state: "running", model_state: "ready", evidence_completeness: "partial", upstream_event_loss: "unknown", telemetry_state: "running", backend_rss_bytes: null, websocket_messages_dropped: null } },
};
const render = (page: "overview" | "activity" | "incidents" | "diagnostics" | "benchmarks", snapshot: AppSnapshot) => renderToStaticMarkup(createElement(Workspace, { page, snapshot }));

test("synthetic presentation inputs preserve long paths, bounded pages and incident labels", () => {
  const activity = render("activity", fixture);
  expect(activity).toContain(longPath);
  expect(activity).toContain("synthetic-test");
  expect(activity).toContain("file-24.txt");
  expect(activity).not.toContain("file-25.txt");
  const incidents = render("incidents", fixture);
  expect(incidents).toContain("fixture-incident");
  expect(incidents).toContain("high severity");
  expect(incidents).toContain("Potentially affected paths");
  expect(incidents).toContain("Synthetic test limitation");
  expect(incidents).toContain(longPath);
});

test("worker status is not presented as a telemetry sequence gap", () => {
  const diagnostics = render("diagnostics", fixture);
  expect(diagnostics).toMatch(/Telemetry sequence gaps<\/span><strong>Unavailable/);
  expect(diagnostics).toMatch(/Telemetry worker<\/span><strong>running/);
});

test("synthetic degraded, loading and failed states remain distinct", () => {
  const degraded = render("overview", fixture);
  expect(degraded).toContain("degraded");
  expect(degraded).toContain("Synthetic test queue loss");
  const loading = render("activity", { ...fixture, events: { state: "loading", reason: "Loading test events" } });
  expect(loading).toContain("Loading");
  const failed = render("activity", { ...fixture, events: { state: "failed", reason: "Synthetic transport failure" } });
  expect(failed).toContain("Failed: Synthetic transport failure");
});

test("one observed minute shows its actual count", () => {
  const html = render("overview", fixture);
  expect(html).toContain("60 events observed");
  expect(html).toContain("2026-01-01T00:00");
  expect(html).not.toContain("No observations available");
  expect(render("overview", {...fixture, events: {state: "ready", data: {items: [], limit: 100, offset: 0}}})).toContain("No observations available");
});

test("connection loading and failure are not reported as disconnected", () => {
  for (const page of ["overview", "diagnostics"] as const) {
    const loading = render(page, { ...disconnectedSnapshot, diagnostics: { state: "loading", reason: "Connecting test" } });
    expect(loading).toContain("Connecting");
    expect(loading).not.toContain("Backend disconnected");
    expect(loading).toMatch(/Backend connect(?:ion|ivity)<\/span><strong>Connecting/i);
    const failed = render(page, { ...disconnectedSnapshot, diagnostics: { state: "failed", reason: "Connection test failed" } });
    expect(failed).toContain("Connection failed");
    expect(failed).not.toContain("Backend disconnected");
    expect(failed).toMatch(/Backend connect(?:ion|ivity)<\/span><strong>Failed/i);
  }
});


test("synthetic benchmark records expose the comparison selector and provenance", () => {
  const html = render("benchmarks", { ...fixture, benchmarks: { state: "ready", data: { availability: "historical", reason: null, results: [
    { name: "Latency", value: 12, unit: "ms", scope: "synthetic held-out", provenance: "test dataset A" },
    { name: "Latency", value: 15, unit: "ms", scope: "historical", provenance: "test dataset B" },
  ] } } });
  expect(html).toContain("Benchmark measure");
  expect(html).toContain("Latency (ms)");
  expect(html).toContain("test dataset A");
  expect(html).toContain("test dataset B");
});

test("benchmark values round visually while retaining accessible precision", () => {
  const html = render("benchmarks", { ...fixture, benchmarks: { state: "ready", data: { availability: "current", reason: null, results: [
    { name: "Observed duration", value: 1.23456, unit: "seconds", scope: "test", provenance: "test data" },
  ] } } });
  expect(html).toContain(">1.235 seconds</span>");
  expect(html).toContain('aria-label="1.23456 seconds"');
});
