/**
 * Compare two renders frame by frame (PSNR, identical frames, worst frames, diff image).
 *   npm run qa:compare -- before.mp4 after.mp4 [--out out/qa/compare] [--width 360]
 */
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { compareRenders } from "../core/qa/node/compare";

const { values, positionals } = parseArgs({ allowPositionals: true, options: { out: { type: "string" }, width: { type: "string" } } });
const [a, b] = positionals;
if (!a || !b) {
  console.error("Usage: npm run qa:compare -- <a.mp4> <b.mp4> [--out dir] [--width N]");
  process.exit(2);
}
const out = path.resolve(values.out ?? "out/qa/compare");
mkdirSync(out, { recursive: true });
const res = await compareRenders(a, b, { width: values.width ? Number(values.width) : undefined, diffFile: path.join(out, "worst-frame-diff.png") });
const fmt = (x: number) => (Number.isFinite(x) ? x.toFixed(2) : "∞");
console.log(`frames: ${res.framesA} vs ${res.framesB}, compared ${res.compared}, identical ${res.identical}`);
console.log(`PSNR mean ${fmt(res.meanPsnr)} dB, min ${fmt(res.minPsnr)} dB`);
for (const w of res.worst) console.log(`  f${w.frame}: PSNR ${fmt(w.psnr)} dB, mean |Δ| ${w.meanAbsDiff.toFixed(3)}, max |Δ| ${w.maxDiff}`);
if (res.diffImage) console.log(`diff image: ${path.relative(process.cwd(), res.diffImage)}`);
writeFileSync(path.join(out, "compare.json"), JSON.stringify(res, (_k, v) => (v === Infinity ? "Infinity" : v), 2));
