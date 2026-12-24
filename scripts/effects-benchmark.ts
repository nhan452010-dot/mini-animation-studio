/**
 * What each technique of the effects laboratory (core/effects/demo) costs on this machine: the same
 * scene is rendered with and without it, one browser tab, and the time between frames is compared.
 *
 *   npm run effects:benchmark                              # all, full size; prints and writes out/effects/costs.json
 *   npm run effects:benchmark -- --only Grass,Water        # some of them
 *   npm run effects:benchmark -- --scale 0.5 --frames 10   # preview size, more frames
 *
 * Run it on an idle machine: anything else that runs at the same time ends up in the numbers.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { parseArgs } from "node:util";
import { openBrowser, renderFrames, selectComposition } from "@remotion/renderer";
import type { EffectsLabProps } from "../core/effects/demo/EffectsLab";
import { TECHNIQUES } from "../core/effects/demo/techniques";
import { resolveBrowserExecutable, resolveGlBackend } from "../core/render/node/environment";
import { machineSummary, startResourceSampler } from "../core/render/node/metrics";
import { bundleStudio } from "../core/render/node/render";

const { values } = parseArgs({
  options: {
    only: { type: "string" },
    scale: { type: "string", default: "1" },
    frames: { type: "string", default: "5" },
    out: { type: "string", default: "out/effects/costs.json" },
  },
});
const scale = Number(values.scale);
const frames = Math.max(2, Number(values.frames));
const only = values.only?.split(",");
const selected = TECHNIQUES.filter((t) => !only || only.includes(t.id));
if (selected.length === 0) throw new Error(`Unknown technique "${values.only}". Known: ${TECHNIQUES.map((t) => t.id).join(", ")}.`);

const browserExecutable = resolveBrowserExecutable();
const chromiumOptions = { gl: resolveGlBackend() };
const { serveUrl } = await bundleStudio();
const browser = await openBrowser("chrome", { browserExecutable, chromiumOptions });

/** Median time between two frames, time until the first one is ready, and the browser's peak memory. */
const measure = async (technique: EffectsLabProps["technique"], off: boolean) => {
  const inputProps: EffectsLabProps = { technique, off, label: false };
  const composition = await selectComposition({ serveUrl, id: `Core-Effects-${technique}`, inputProps, puppeteerInstance: browser, browserExecutable });
  const started = performance.now();
  const stamps: number[] = [];
  const sampler = startResourceSampler(100);
  await renderFrames({
    serveUrl,
    composition,
    inputProps,
    scale,
    frameRange: [40, 39 + frames],
    imageFormat: "jpeg",
    outputDir: null,
    concurrency: 1,
    puppeteerInstance: browser,
    browserExecutable,
    chromiumOptions,
    onStart: () => undefined,
    onFrameUpdate: () => undefined,
    onFrameBuffer: () => void stamps.push(performance.now()),
    logLevel: "error",
    onBrowserLog: () => undefined,
  });
  const peakMb = sampler.stop().peakRssMb.browser;
  const steps = stamps.slice(1).map((t, i) => t - stamps[i]).sort((a, b) => a - b);
  return { frameMs: Math.round(steps[Math.floor(steps.length / 2)]), firstMs: Math.round(stamps[0] - started), peakMb };
};

const results = [];
for (const { id, title } of selected) {
  const without = await measure(id, true);
  const withIt = await measure(id, false);
  const row = { id, title, withoutMs: without.frameMs, withMs: withIt.frameMs, costMs: withIt.frameMs - without.frameMs, extraStartMs: withIt.firstMs - without.firstMs, extraMemoryMb: withIt.peakMb - without.peakMb };
  results.push(row);
  console.log(`${id.padEnd(20)} without ${String(row.withoutMs).padStart(5)} ms  with ${String(row.withMs).padStart(5)} ms  cost ${String(row.costMs).padStart(5)} ms/frame  memory ${row.extraMemoryMb >= 0 ? "+" : ""}${row.extraMemoryMb} MB`);
}
await browser.close({ silent: true });

const out = path.resolve(values.out);
mkdirSync(path.dirname(out), { recursive: true });
writeFileSync(out, `${JSON.stringify({ date: new Date().toISOString().slice(0, 10), machine: machineSummary(), cpus: os.cpus().length, width: 1440 * scale, height: 2560 * scale, frames, results }, null, 2)}\n`);
console.log(`Written: ${path.relative(process.cwd(), out)}`);
