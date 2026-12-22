/** Compare SF01 checkouts using identical PNG samples and two render workers. */
import { mkdirSync, writeFileSync } from "node:fs";
import { renderFrames, selectComposition } from "@remotion/renderer";
import { bundleStudio } from "../core/render/node/render";
import { resolveBrowserExecutable, resolveGlBackend } from "../core/render/node/environment";

const label = process.argv[2];
if (!label || !/^[a-z0-9-]+$/.test(label)) throw new Error("Supply a run name (letters, digits and hyphens)");
const outputDir = "out/grass/" + label;
mkdirSync(outputDir, { recursive: true });
const { serveUrl } = await bundleStudio();
const common = {
  serveUrl,
  inputProps: {},
  browserExecutable: resolveBrowserExecutable(),
  chromiumOptions: { gl: resolveGlBackend() },
};
const composition = await selectComposition({ ...common, id: "Style-Celestial-SF01-GoldenMeadow" });
// Include adjacent frames at both ends and in the moving part of the shot.
const frames = [0, 16, 32, 48, 64, 80, 96, 116].flatMap(start => [0, 1, 2, 3].map(i => start + i));
const times: number[] = [];
const start = performance.now();
await renderFrames({
  ...common, composition, frames, scale: 0.5, imageFormat: "png", outputDir, concurrency: 2,
  onStart: () => console.log("Rendering", outputDir),
  onFrameUpdate: (n) => { times.push(performance.now() - start); console.log(n, times.at(-1)); },
});
const elapsedMs = performance.now() - start;
if (times.length !== frames.length) throw new Error("Unexpected frame count");
const stats = {
  frames, elapsedMs, completionMs: times,
  secondsPerFrame: elapsedMs / frames.length / 1000,
  warmSecondsPerFrame: (times[times.length - 1] - times[3]) / (frames.length - 4) / 1000,
};
console.log(stats);
writeFileSync(outputDir + "/timing.json", JSON.stringify(stats, null, 2) + "\n");
