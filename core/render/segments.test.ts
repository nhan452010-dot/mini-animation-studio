import { mkdtempSync, utimesSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { claim, defaultBrowsers } from "./node/segments";
import { planSegments } from "./segments";

describe("segments", () => {
  it("cover every frame once, cut at the boundaries and stay short", () => {
    const plan = planSegments([10, 299], { boundaries: [0, 10, 100, 115, 115, 299, 300, 999], maxFrames: 60 });
    expect(plan.flatMap((s) => Array.from({ length: s.to - s.from + 1 }, (_, i) => s.from + i))).toEqual(Array.from({ length: 290 }, (_, i) => i + 10));
    for (const b of [10, 100, 115, 299]) expect(plan.some((s) => s.from === b), String(b)).toBe(true);
    expect(Math.max(...plan.map((s) => s.to - s.from + 1))).toBeLessThanOrEqual(60);
  });

  it("are of equal length instead of ending in a short rest", () => {
    expect(planSegments([0, 90], { maxFrames: 90 }).map((s) => s.to - s.from + 1)).toEqual([45, 46]);
    expect(planSegments([7, 7])).toEqual([{ from: 7, to: 7 }]);
  });

  it("refuse impossible input", () => {
    expect(() => planSegments([5, 4])).toThrow("No frames");
    expect(() => planSegments([0, 4], { maxFrames: 0 })).toThrow("at least one frame");
  });
});

describe("sharing a render", () => {
  it("gives a segment to one machine, and to another once the first has stopped", () => {
    const file = path.join(mkdtempSync(path.join(tmpdir(), "claim-")), "a.claim");
    const first = claim(file);
    expect(first).not.toBeNull();
    expect(claim(file)).toBeNull();
    const old = new Date(Date.now() - 10 * 60_000);
    utimesSync(file, old, old);
    const second = claim(file);
    expect(second).not.toBeNull();
    second!.release();
    expect(claim(file)).not.toBeNull();
    first!.release();
  });

  it("runs as many browsers as cores and memory allow", () => {
    expect(defaultBrowsers(4, 14e9)).toBe(4);
    expect(defaultBrowsers(8, 6e9)).toBe(2);
    expect(defaultBrowsers(4, 1e9)).toBe(1);
  });
});
