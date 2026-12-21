/**
 * Render-pipeline verification with real renders (writes out/verify/report.{json,md}):
 *  1. Determinism of stills: the same frames rendered twice in separate browsers are pixel-identical.
 *  2. Determinism of video: two renders with different concurrency decode to identical frames.
 *  3. Frame completeness: the frame code proves no missing / duplicated / reordered frames.
 *  4. Levels: gray steps survive PNG capture exactly and H.264 yuv420p (bt709) within tolerance.
 *  5. Configurability: a 16:9 render at 24 fps from the same composition validates via FFprobe.
 *
 *   npm run render:verify
 */
import { renderStill, selectComposition } from "@remotion/renderer";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { GRAY_ROW, GRAY_STEPS } from "../core/render/test-card-spec";
import { resolveBrowserExecutable, resolveGlBackend } from "../core/render/node/environment";
import { compareImages, extractFrames, hashFrames, readImageRgb } from "../core/render/node/frames";
import { bundleStudio, runRender, summarizeRenderLog } from "../core/render/node/render";

const OUT = path.resolve("out/verify");
mkdirSync(OUT, { recursive: true });
const comp = "Core-Render-TestCard";
const results: { check: string; ok: boolean; detail: string; data?: unknown }[] = [];
const record = (check: string, ok: boolean, detail: string, data?: unknown) => {
  results.push({ check, ok, detail, data });
  console.log(`${ok ? "PASS" : "FAIL"}  ${check}: ${detail}`);
};

const { serveUrl } = await bundleStudio();
const browserExecutable = resolveBrowserExecutable();
const chromiumOptions = { gl: resolveGlBackend() };
const composition = await selectComposition({ serveUrl, id: comp, browserExecutable, chromiumOptions, logLevel: "error" });

// 1. Still determinism (separate browser launches).
for (const frame of [0, 45, 120]) {
  const files = ["a", "b"].map((run) => path.join(OUT, `still-f${frame}-${run}.png`));
  for (const output of files) {
    await renderStill({ serveUrl, composition, frame, output, scale: 0.5, browserExecutable, chromiumOptions, logLevel: "error", overwrite: true });
  }
  const cmp = compareImages(readImageRgb(files[0]!).pixels, readImageRgb(files[1]!).pixels);
  record(`still-determinism-f${frame}`, cmp.identical, cmp.identical ? "pixel-identical across two browser launches" : `${cmp.differingPixels} px differ, max Δ ${cmp.maxChannelDiff}`, cmp);
}

// 2 + 3. Video determinism across concurrency, and frame completeness.
const videos: string[] = [];
for (const concurrency of [1, 2]) {
  const output = path.join(OUT, `video-c${concurrency}.mp4`);
  const log = await runRender({
    job: { compositionId: comp, quality: "preview", frameRange: [0, 59], output, overrides: { concurrency } },
    serveUrl,
    logDir: OUT,
    verifyFrameCode: true,
    quiet: true,
  });
  console.log(summarizeRenderLog(log));
  const fc = log.validation?.frameCode;
  record(`frame-completeness-c${concurrency}`, log.status === "ok" && !!fc?.ok, fc ? `${fc.decoded}/60 frame codes decoded in order, min contrast margin ${fc.minMargin}` : log.error?.message ?? "no frame code", fc);
  videos.push(output);
}
const [ha, hb] = [await hashFrames(videos[0]!), await hashFrames(videos[1]!)];
const same = ha.filter((h, i) => h === hb[i]).length;
record("video-determinism-c1-vs-c2", same === ha.length && ha.length === hb.length, `${same}/${ha.length} decoded frames identical between concurrency 1 and 2`);

// 4. Levels: PNG still at full scale (exact) and H.264 frame (tolerance 3).
const chipCenters = (width: number, height: number) => {
  const v = height / 2560;
  const u = Math.min(width / 1440, v);
  const x0 = GRAY_ROW.sideMargin * u;
  const w = width - 2 * GRAY_ROW.sideMargin * u;
  const y = Math.round(GRAY_ROW.top * v + (GRAY_ROW.height * u) / 2);
  return GRAY_STEPS.map((_, i) => ({ x: Math.round(x0 + ((i + 0.5) * w) / GRAY_STEPS.length), y }));
};
const sampleLevels = (file: string) => {
  const img = readImageRgb(file);
  return chipCenters(img.width, img.height).map(({ x, y }) => {
    let sum = 0;
    let n = 0;
    for (let dy = -4; dy <= 4; dy++) {
      for (let dx = -4; dx <= 4; dx++) {
        const i = ((y + dy) * img.width + (x + dx)) * 3;
        sum += (img.pixels[i]! + img.pixels[i + 1]! + img.pixels[i + 2]!) / 3;
        n++;
      }
    }
    return Math.round((sum / n) * 10) / 10;
  });
};
const pngStill = path.join(OUT, "levels-still-f0.png");
await renderStill({ serveUrl, composition, frame: 0, output: pngStill, scale: 1, browserExecutable, chromiumOptions, logLevel: "error", overwrite: true });
const pngLevels = sampleLevels(pngStill);
const pngMax = Math.max(...pngLevels.map((l, i) => Math.abs(l - GRAY_STEPS[i]!)));
record("levels-png-capture", pngMax <= 1, `max deviation ${pngMax} of 255 across ${GRAY_STEPS.length} gray steps`, { expected: GRAY_STEPS, actual: pngLevels });

const std = path.join(OUT, "levels-standard.mp4");
const stdLog = await runRender({ job: { compositionId: comp, quality: "standard", frameRange: [0, 1], output: std }, serveUrl, logDir: OUT, quiet: true });
const [stdFrame] = extractFrames(std, [0], OUT, { prefix: "levels-standard" });
const h264Levels = sampleLevels(stdFrame!);
const h264Max = Math.max(...h264Levels.map((l, i) => Math.abs(l - GRAY_STEPS[i]!)));
const probeV = stdLog.output?.probe?.video;
record(
  "levels-h264-bt709",
  h264Max <= 3,
  `max deviation ${h264Max} of 255 after JPEG capture + H.264 yuv420p (color_space=${probeV?.colorSpace}, range=${probeV?.colorRange})`,
  { expected: GRAY_STEPS, actual: h264Levels },
);

// 5. Configurability: same composition at 16:9 and 24 fps.
const wide = await runRender({
  job: { compositionId: comp, quality: "preview", frameRange: [0, 23], output: path.join(OUT, "wide-16x9-24fps.mp4"), overrides: { width: 1920, height: 1080, fps: 24 } },
  serveUrl,
  logDir: OUT,
  verifyFrameCode: true,
  quiet: true,
});
const wv = wide.output?.probe?.video;
record("configurable-format", wide.status === "ok", `${wv?.width}x${wv?.height} @ ${wv?.fpsRational} (${wv?.frames} frames) from a 1440x2560@30 composition`, { status: wide.status, error: wide.error });
extractFrames(path.join(OUT, "wide-16x9-24fps.mp4"), [12], OUT, { prefix: "wide-16x9" });

const ok = results.every((r) => r.ok);
writeFileSync(path.join(OUT, "report.json"), JSON.stringify({ createdAt: new Date().toISOString(), ok, results }, null, 2));
writeFileSync(
  path.join(OUT, "report.md"),
  ["# Render verification", "", `Overall: ${ok ? "PASS" : "FAIL"}`, "", "| Check | Result | Detail |", "|---|---|---|", ...results.map((r) => `| ${r.check} | ${r.ok ? "PASS" : "FAIL"} | ${r.detail} |`), ""].join("\n"),
);
console.log(`\n${ok ? "All checks passed" : "Some checks FAILED"}. Report: out/verify/report.md`);
process.exit(ok ? 0 : 1);
