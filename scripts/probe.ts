/**
 * FFprobe a media file and optionally validate it.
 *   npm run probe -- out/renders/x.mp4
 *   npm run probe -- out/renders/x.mp4 --width 1440 --height 2560 --fps 30 --frames 150 --frame-code
 */
import { parseArgs } from "node:util";
import { probeMedia, validateOutput } from "../core/render/node/ffprobe";
import { verifyFrameCodes } from "../core/render/node/frames";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    width: { type: "string" },
    height: { type: "string" },
    fps: { type: "string" },
    frames: { type: "string" },
    duration: { type: "string" },
    "frame-code": { type: "boolean", default: false },
  },
});
const file = positionals[0];
if (!file) {
  console.error("Usage: npm run probe -- <file> [--width N --height N --fps N --frames N --duration S --frame-code]");
  process.exit(2);
}
const n = (v?: string) => (v === undefined ? undefined : Number(v));
const probe = probeMedia(file, { countFrames: true });
console.log(JSON.stringify(probe, null, 2));
const issues = validateOutput(probe, {
  width: n(values.width),
  height: n(values.height),
  fps: n(values.fps),
  frames: n(values.frames),
  durationSec: n(values.duration),
});
for (const i of issues) console.log(`FAIL ${i.check}: ${i.message}`);
let ok = issues.length === 0;
if (values["frame-code"]) {
  const total = probe.video?.frames ?? 0;
  const fc = await verifyFrameCodes(file, [...Array(n(values.frames) ?? total).keys()]);
  console.log(`frame code: ${fc.ok ? "complete" : "PROBLEM"} ${JSON.stringify({ ...fc, missing: fc.missing.slice(0, 20) })}`);
  ok = ok && fc.ok;
}
console.log(ok ? "OK" : "FAILED");
process.exit(ok ? 0 : 1);
