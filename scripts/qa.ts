/**
 * Technical QA of a rendered video → Markdown + HTML + JSON report.
 *
 *   npm run qa -- out/renders/x.mp4
 *   npm run qa -- out/renders/x.mp4 --context qa-context.json --style celestial
 *   npm run qa -- out/renders/x.mp4 --frame-code --expect 720x1280@30 --frames 150
 *   npm run qa -- out/renders/x.mp4 --layout Core-QA-TestPattern --layout-frames 0,60 --assets core,styles,projects,src
 *
 * The context file follows QaContextSchema (core/qa/config.ts): expectations, intentional static
 * shots / black frames / cuts / silences, and threshold overrides.
 */
import { readFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import type { QaContextInput } from "../core/qa/config";
import { scanStaticAssets } from "../core/qa/node/assets";
import { collectLayoutBoxes } from "../core/qa/node/layout";
import { runQa } from "../core/qa/node/run-qa";
import { bundleStudio } from "../core/render/node/render";
import { inspectPack } from "../core/style-registry/node/discover";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    context: { type: "string" },
    style: { type: "string" },
    out: { type: "string" },
    "frame-code": { type: "boolean" },
    expect: { type: "string" },
    frames: { type: "string" },
    "require-audio": { type: "boolean" },
    lufs: { type: "string" },
    layout: { type: "string" },
    "layout-frames": { type: "string" },
    props: { type: "string" },
    assets: { type: "string" },
  },
});
const video = positionals[0];
if (!video) {
  console.error("Usage: npm run qa -- <video> [--context file.json] [--style id] [--frame-code] [--expect WxH@fps] [--frames N] [--layout CompositionId] [--assets dirs]");
  process.exit(2);
}
const ctx: QaContextInput = values.context ? JSON.parse(readFileSync(values.context, "utf8")) : {};
ctx.expected = { ...ctx.expected };
if (values.expect) {
  const m = /^(\d+)x(\d+)(?:@(\d+(?:\.\d+)?))?$/.exec(values.expect);
  if (!m) throw new Error(`--expect must look like 1440x2560@30, got ${values.expect}`);
  ctx.expected.width = Number(m[1]);
  ctx.expected.height = Number(m[2]);
  if (m[3]) ctx.expected.fps = Number(m[3]);
}
if (values.frames) ctx.expected.frames = Number(values.frames);
if (values["require-audio"]) ctx.expected.requireAudio = true;
if (values.lufs) ctx.expected.lufs = Number(values.lufs);
if (values["frame-code"]) ctx.frameCode = true;
if (values.style) {
  const pack = inspectPack(path.resolve("styles", values.style));
  if (!pack.manifest) throw new Error(`Style "${values.style}" has no valid styles/${values.style}/style.json.`);
  ctx.styleId = pack.manifest.id;
  ctx.styleThresholds = pack.manifest.qa.thresholds;
}

let layout;
if (values.layout) {
  const { serveUrl } = await bundleStudio();
  const frames = (values["layout-frames"] ?? "0").split(",").map(Number);
  const measured = await collectLayoutBoxes({ serveUrl, compositionId: values.layout, frames, inputProps: values.props ? JSON.parse(values.props) : {} });
  if (measured.framesWithoutProbe.length) throw new Error(`No <QaLayoutProbe> output at frames ${measured.framesWithoutProbe.join(", ")}.`);
  layout = { boxes: measured.boxes, canvas: measured.canvas };
}
const assetIssues = values.assets ? scanStaticAssets(values.assets.split(",").map((d) => path.resolve(d))).issues : undefined;

const report = await runQa({ video, context: ctx, outDir: values.out, layout, assetIssues });
for (const c of report.checks) console.log(`${c.status.toUpperCase().padEnd(7)} ${c.check.padEnd(18)} ${c.summary}`);
for (const i of report.checks.flatMap((c) => c.issues)) if (i.severity === "error" || i.severity === "warning") console.log(`  ${i.severity}: ${i.message}`);
console.log(`\n${report.status.toUpperCase()} — ${report.reportFiles?.html}`);
process.exit(report.status === "fail" ? 1 : 0);
