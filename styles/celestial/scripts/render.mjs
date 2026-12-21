#!/usr/bin/env node
/**
 * CELESTIAL render helper (bundles once, renders many).
 *   node styles/celestial/scripts/render.mjs still <compId> <frame,frame> <outDir> [--scale=1] [--size=WxH] [--props=json]
 *   node styles/celestial/scripts/render.mjs video <compId> <out.mp4> [--scale=1] [--frames=a-b]
 * Uses ANGLE + SwiftShader so it runs on GPU-less Linux.
 */
import path from "node:path";
import fs from "node:fs";
import { bundle } from "@remotion/bundler";
import { renderStill, renderMedia, selectComposition } from "@remotion/renderer";

const args = process.argv.slice(2);
const flags = Object.fromEntries(args.filter((a) => a.startsWith("--")).map((a) => { const [k, v] = a.slice(2).split("="); return [k, v ?? "true"]; }));
const pos = args.filter((a) => !a.startsWith("--"));
const [mode, compId] = pos;
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../..");
const browserExecutable = process.env.REMOTION_BROWSER ?? (fs.existsSync("/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell") ? "/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell" : undefined);
const chromiumOptions = { gl: "swangle" };
const inputProps = flags.props ? JSON.parse(flags.props) : {};
const scale = Number(flags.scale ?? 1);

const t0 = Date.now();
const serveUrl = flags.serve ?? (await bundle({ entryPoint: path.join(root, "src/index.ts"), onProgress: () => {} }));
const tb = Date.now();
let composition = await selectComposition({ serveUrl, id: compId, inputProps, browserExecutable, chromiumOptions });
if (flags.size) {
  const [w, h] = flags.size.split("x").map(Number);
  composition = { ...composition, width: w, height: h };
}
const log = [];
if (mode === "still") {
  const frames = pos[2].split(",").map(Number);
  const outDir = pos[3];
  fs.mkdirSync(outDir, { recursive: true });
  for (const f of frames) {
    const ts = Date.now();
    const output = path.resolve(outDir, `${compId}_f${String(f).padStart(4, "0")}${flags.suffix ?? ""}.png`);
    await renderStill({ composition, serveUrl, frame: f, output, inputProps, scale, browserExecutable, chromiumOptions, imageFormat: "png", timeoutInMilliseconds: 600000 });
    const dt = (Date.now() - ts) / 1000;
    log.push({ compId, frame: f, output, seconds: dt, width: composition.width * scale, height: composition.height * scale });
    console.log(`still ${output} ${dt.toFixed(1)}s`);
  }
} else if (mode === "video") {
  const output = path.resolve(pos[2]);
  fs.mkdirSync(path.dirname(output), { recursive: true });
  const frameRange = flags.frames ? flags.frames.split("-").map(Number) : null;
  let last = 0;
  await renderMedia({
    composition, serveUrl, codec: "h264", outputLocation: output, inputProps, scale, browserExecutable, chromiumOptions,
    concurrency: Number(flags.concurrency ?? 2), crf: 18, imageFormat: "jpeg", jpegQuality: 92, frameRange,
    timeoutInMilliseconds: 600000,
    onProgress: ({ renderedFrames }) => { if (renderedFrames - last >= 15) { last = renderedFrames; console.log(`  frames ${renderedFrames}`); } },
  });
  const dt = (Date.now() - tb) / 1000;
  log.push({ compId, output, seconds: dt, frames: frameRange ? frameRange[1] - frameRange[0] + 1 : composition.durationInFrames, width: composition.width * scale, height: composition.height * scale });
  console.log(`video ${output} ${dt.toFixed(1)}s`);
}
const logFile = path.join(root, "out/render-log.jsonl");
fs.mkdirSync(path.dirname(logFile), { recursive: true });
for (const l of log) fs.appendFileSync(logFile, JSON.stringify({ ...l, bundleSeconds: (tb - t0) / 1000, at: new Date().toISOString() }) + "\n");
