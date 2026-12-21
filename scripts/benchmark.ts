/**
 * Rendering benchmarks on this machine. Every number comes from an actual render.
 *
 *   npm run benchmark                      # default matrix, writes docs/benchmarks/<date>-<host>.{json,md}
 *   npm run benchmark -- --only preview    # runs whose name contains "preview"
 *   npm run benchmark -- --out out/bench   # write results elsewhere
 */
import { mkdirSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { parseArgs } from "node:util";
import type { RenderJobInput } from "../core/render/presets";
import { machineSummary } from "../core/render/node/metrics";
import { bundleStudio, runRender, type RenderLog } from "../core/render/node/render";

const { values } = parseArgs({ options: { only: { type: "string" }, out: { type: "string" } } });

interface Run {
  name: string;
  job: RenderJobInput;
  note: string;
}
const heavy = "Core-Render-TestCard";
const light = "Core-Render-TestCardLight";
const f60: [number, number] = [0, 59];
const f30: [number, number] = [0, 29];

const RUNS: Run[] = [
  { name: "light-preview-c1", job: { compositionId: light, quality: "preview", frameRange: f60, overrides: { concurrency: 1 } }, note: "2D-dominated baseline" },
  { name: "heavy-preview-c1", job: { compositionId: heavy, quality: "preview", frameRange: f60, overrides: { concurrency: 1 } }, note: "3D load, StudioCanvas dpr = render scale" },
  { name: "heavy-preview-c1-r3fdpr", job: { compositionId: heavy, quality: "preview", frameRange: f60, inputProps: { dpr: [1, 2] }, overrides: { concurrency: 1 } }, note: "same, R3F default dpr [1,2]" },
  { name: "heavy-preview-c2", job: { compositionId: heavy, quality: "preview", frameRange: f60, overrides: { concurrency: 2 } }, note: "2 browser tabs" },
  { name: "heavy-preview-c4", job: { compositionId: heavy, quality: "preview", frameRange: f60, overrides: { concurrency: 4 } }, note: "4 browser tabs" },
  { name: "heavy-draft-c2", job: { compositionId: heavy, quality: "draft", frameRange: f60, overrides: { concurrency: 2 } }, note: "quarter size" },
  { name: "heavy-standard-c1", job: { compositionId: heavy, quality: "standard", frameRange: f30, overrides: { concurrency: 1 } }, note: "full size, jpeg 92" },
  { name: "heavy-standard-c2", job: { compositionId: heavy, quality: "standard", frameRange: f30, overrides: { concurrency: 2 } }, note: "full size, jpeg 92" },
  { name: "heavy-production-c1", job: { compositionId: heavy, quality: "production", frameRange: f30, overrides: { concurrency: 1 } }, note: "full size, png, crf 16 slow" },
  { name: "heavy-production-c2", job: { compositionId: heavy, quality: "production", frameRange: f30, overrides: { concurrency: 2 } }, note: "full size, png, crf 16 slow" },
];

const selected = RUNS.filter((r) => !values.only || r.name.includes(values.only));
const outDir = path.resolve(values.out ?? "docs/benchmarks");
const stamp = new Date().toISOString().slice(0, 10);
const base = `${stamp}-${os.cpus().length}cpu-${os.hostname().replace(/[^a-z0-9-]/gi, "").slice(0, 16) || "host"}`;

console.log(`Bundling once for ${selected.length} runs…`);
const bundle = await bundleStudio();
const results: { run: Run; log: RenderLog }[] = [];
for (const run of selected) {
  const log = await runRender({
    job: { ...run.job, output: path.join(os.tmpdir(), "studio-bench", `${run.name}.mp4`) },
    serveUrl: bundle.serveUrl,
    logDir: null,
    quiet: true,
    verifyFrameCode: true,
  });
  results.push({ run, log });
  const r = log.resources;
  console.log(
    `${log.status === "ok" ? "ok  " : "FAIL"} ${run.name.padEnd(26)} ${String(log.frames?.renderFps ?? "-").padStart(6)} fps  ` +
      `${((log.timings.renderMs ?? 0) / 1000).toFixed(1).padStart(6)} s  peak ${r?.peakRssMb.total ?? "-"} MB  CPU ${r?.meanCpuPercent ?? "-"} %` +
      (log.error ? `  ${log.error.message.split("\n")[0]}` : ""),
  );
}

const rows = results.map(({ run, log }) => ({
  name: run.name,
  composition: run.job.compositionId,
  quality: run.job.quality,
  output: log.settings ? `${log.settings.output.width}x${log.settings.output.height}` : "-",
  imageFormat: log.settings?.imageFormat ?? "-",
  concurrency: log.settings?.concurrency ?? "-",
  frames: log.frames?.expected ?? 0,
  renderSec: (log.timings.renderMs ?? 0) / 1000,
  fps: log.frames?.renderFps ?? 0,
  secPerFrame: log.frames?.renderFps ? Math.round((1 / log.frames.renderFps) * 1000) / 1000 : null,
  peakMemMb: log.resources?.peakRssMb.total ?? null,
  peakBrowserMb: log.resources?.peakRssMb.browser ?? null,
  meanCpuPercent: log.resources?.meanCpuPercent ?? null,
  fileMb: log.output ? Math.round((log.output.sizeBytes / 1e6) * 100) / 100 : null,
  framesComplete: log.validation?.frameCode?.ok ?? null,
  status: log.status,
  note: run.note,
}));

mkdirSync(outDir, { recursive: true });
const machine = machineSummary();
const payload = { createdAt: new Date().toISOString(), machine, bundleMs: bundle.ms, gl: results[0]?.log.environment.gl, rows };
writeFileSync(path.join(outDir, `${base}.json`), JSON.stringify(payload, null, 2));
const md = [
  `# Render benchmark ${stamp}`,
  "",
  `Machine: ${machine.cpuCount} × ${machine.cpuModel}, ${machine.totalMemGb} GB RAM, ${machine.platform}, Node ${machine.node}. WebGL: gl=${payload.gl}. Bundle: ${(bundle.ms / 1000).toFixed(1)} s.`,
  "Composition canvas 1440×2560 @ 30 fps. Render time excludes bundling and includes encoding. Frame completeness verified by decoding the frame code from each output.",
  "",
  "| Run | Output | Capture | Conc. | Frames | Render s | fps | s/frame | Peak MB | CPU % | File MB | Frames OK | Note |",
  "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
  ...rows.map(
    (r) =>
      `| ${r.name} | ${r.output} | ${r.imageFormat} | ${r.concurrency} | ${r.frames} | ${r.renderSec.toFixed(1)} | ${r.fps} | ${r.secPerFrame ?? "-"} | ${r.peakMemMb ?? "-"} | ${r.meanCpuPercent ?? "-"} | ${r.fileMb ?? "-"} | ${r.framesComplete === null ? "-" : r.framesComplete ? "yes" : "NO"} | ${r.note} |`,
  ),
  "",
].join("\n");
writeFileSync(path.join(outDir, `${base}.md`), md);
console.log(`\nWrote ${path.relative(process.cwd(), path.join(outDir, base))}.{json,md}`);
process.exit(results.every((r) => r.log.status === "ok") ? 0 : 1);
