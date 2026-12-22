/**
 * Render a composition with a quality preset, write a JSON render log and validate the output.
 *
 *   npm run render -- Core-Render-TestCard --quality preview
 *   npm run render -- Core-Render-TestCard --quality production --frames 0-59 --verify-frame-code
 *   npm run render -- Core-Render-TestCard --still 45 --quality standard
 *   npm run render -- Core-Audio-Mix --audio out/mix.wav      # sound track from `npm run audio -- mix`
 *   npm run render -- --job path/to/job.json
 */
import { readFileSync } from "node:fs";
import { parseArgs } from "node:util";
import type { RenderJobInput } from "../core/render/presets";
import { runRender, summarizeRenderLog } from "../core/render/node/render";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    job: { type: "string" },
    quality: { type: "string", short: "q" },
    out: { type: "string", short: "o" },
    still: { type: "string" },
    frames: { type: "string" },
    props: { type: "string" },
    audio: { type: "string" },
    concurrency: { type: "string" },
    scale: { type: "string" },
    width: { type: "string" },
    height: { type: "string" },
    fps: { type: "string" },
    crf: { type: "string" },
    "image-format": { type: "string" },
    "verify-frame-code": { type: "boolean", default: false },
    "no-log": { type: "boolean", default: false },
  },
});

const num = (v: string | undefined) => (v === undefined ? undefined : Number(v));
const parseFrames = (v: string | undefined): RenderJobInput["frameRange"] => {
  if (v === undefined) return undefined;
  const m = /^(\d+)(?:-(\d+))?$/.exec(v);
  if (!m) throw new Error(`--frames expects N or A-B, got "${v}"`);
  return m[2] === undefined ? Number(m[1]) : [Number(m[1]), Number(m[2])];
};

const fromFile: Partial<RenderJobInput> = values.job ? JSON.parse(readFileSync(values.job, "utf8")) : {};
const compositionId = positionals[0] ?? fromFile.compositionId;
if (!compositionId) {
  console.error("Usage: npm run render -- <compositionId> [--quality draft|preview|standard|production] [options]");
  process.exit(2);
}
const concurrency = values.concurrency?.endsWith("%") ? values.concurrency : num(values.concurrency);
const job: RenderJobInput = {
  ...fromFile,
  compositionId,
  quality: (values.quality ?? fromFile.quality) as RenderJobInput["quality"],
  output: values.out ?? fromFile.output,
  still: num(values.still) ?? fromFile.still,
  frameRange: parseFrames(values.frames) ?? fromFile.frameRange,
  inputProps: values.props ? JSON.parse(values.props) : fromFile.inputProps,
  audio: values.audio ? { ...fromFile.audio, file: values.audio } : fromFile.audio,
  overrides: Object.fromEntries(
    Object.entries({
      ...fromFile.overrides,
      concurrency,
      scale: num(values.scale),
      width: num(values.width),
      height: num(values.height),
      fps: num(values.fps),
      crf: num(values.crf),
      imageFormat: values["image-format"],
    }).filter(([, v]) => v !== undefined),
  ),
};

const log = await runRender({ job, verifyFrameCode: values["verify-frame-code"], logDir: values["no-log"] ? null : undefined });
console.log(summarizeRenderLog(log));
if (log.status !== "ok" && log.error?.stack) console.error(log.error.stack);
process.exit(log.status === "ok" ? 0 : 1);
