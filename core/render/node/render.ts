/**
 * Node-only: programmatic rendering with presets, logging, resource metrics and output validation.
 * CLI wrapper: scripts/render.ts (npm run render).
 */
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import type { VideoConfig } from "remotion";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { syncAssets } from "../../assets/node/library";
import { muxAudio } from "../../audio/node/mixdown";
import {
  RenderJobSchema,
  resolveRenderSettings,
  type RenderJob,
  type RenderJobInput,
  type ResolvedRenderSettings,
} from "../presets";
import { resolveBinary, resolveBrowserExecutable, resolveGlBackend } from "./environment";
import { probeMedia, validateOutput, type MediaProbe, type ValidationIssue } from "./ffprobe";
import { verifyFrameCodes } from "./frames";
import { machineSummary, startResourceSampler, type ResourceSummary } from "./metrics";

export const DEFAULT_ENTRY = "src/index.ts";
export const DEFAULT_LOG_DIR = "out/logs";

export interface BundleResult {
  serveUrl: string;
  ms: number;
}

/**
 * Bundles the studio once; reuse `serveUrl` for many renders in the same process. Publishes the
 * shared assets first, because the bundle takes a copy of public/.
 */
export async function bundleStudio(entryPoint = DEFAULT_ENTRY): Promise<BundleResult> {
  const t0 = performance.now();
  syncAssets(process.cwd());
  const serveUrl = await bundle({ entryPoint: path.resolve(entryPoint), onProgress: () => undefined });
  return { serveUrl, ms: Math.round(performance.now() - t0) };
}

export interface RenderRunOptions {
  job: RenderJobInput;
  /** Reuse an existing bundle; otherwise the studio is bundled first. */
  serveUrl?: string;
  entryPoint?: string;
  /** Composition from an earlier selectComposition() with the same bundle and props, to save starting a browser for it. */
  composition?: VideoConfig;
  /** Directory for the JSON render log; null disables the log file. */
  logDir?: string | null;
  /** Decode the frame code from the output to prove frame completeness (test compositions only). */
  verifyFrameCode?: boolean;
  onProgress?: (info: { renderedFrames: number; encodedFrames: number; totalFrames: number; progress: number }) => void;
  quiet?: boolean;
}

export interface RenderLog {
  status: "ok" | "failed";
  startedAt: string;
  job: RenderJob;
  settings?: ResolvedRenderSettings;
  environment: ReturnType<typeof machineSummary> & {
    browserExecutable: string | null;
    gl: string;
    remotion: string;
    ffprobe: string | null;
  };
  timings: { bundleMs: number | null; selectMs?: number; renderMs?: number; validateMs?: number; totalMs: number };
  frames?: { expected: number; renderFps?: number };
  resources?: ResourceSummary;
  output?: { path: string; sizeBytes: number; probe?: MediaProbe };
  validation?: { issues: ValidationIssue[]; frameCode?: Awaited<ReturnType<typeof verifyFrameCodes>> };
  slowestFrames?: { frame: number; ms: number }[];
  error?: { message: string; stack?: string; frame?: number | null; name?: string };
  logFile?: string;
}

const remotionVersion = (): string => {
  try {
    return JSON.parse(readFileSync(path.resolve("node_modules/remotion/package.json"), "utf8")).version;
  } catch {
    return "unknown";
  }
};

/** Frame numbers a job will render, in order. */
export function framesForJob(job: RenderJob, durationInFrames: number): number[] {
  if (job.still !== undefined) return [job.still];
  let [start, end] = [0, durationInFrames - 1];
  if (typeof job.frameRange === "number") [start, end] = [job.frameRange, job.frameRange];
  else if (Array.isArray(job.frameRange)) [start, end] = job.frameRange;
  const frames: number[] = [];
  for (let f = start; f <= end; f++) frames.push(f);
  return frames;
}

/** Renders one job (video or still) and returns a structured log; never throws for render errors. */
export async function runRender(options: RenderRunOptions): Promise<RenderLog> {
  const t0 = performance.now();
  const job = RenderJobSchema.parse(options.job);
  const browserExecutable = resolveBrowserExecutable();
  const gl = resolveGlBackend();
  let ffprobePath: string | null = null;
  try {
    ffprobePath = resolveBinary("ffprobe").path;
  } catch {
    ffprobePath = null;
  }
  const log: RenderLog = {
    status: "failed",
    startedAt: new Date().toISOString(),
    job,
    environment: { ...machineSummary(), browserExecutable, gl, remotion: remotionVersion(), ffprobe: ffprobePath },
    timings: { bundleMs: null, totalMs: 0 },
  };
  const say = (msg: string) => {
    if (!options.quiet) console.log(msg);
  };

  let sampler: ReturnType<typeof startResourceSampler> | null = null;
  try {
    let serveUrl = options.serveUrl;
    if (!serveUrl) {
      say("Bundling…");
      const b = await bundleStudio(options.entryPoint);
      serveUrl = b.serveUrl;
      log.timings.bundleMs = b.ms;
    }
    const chromiumOptions = { gl };
    const tSelect = performance.now();
    const composition = options.composition ?? await selectComposition({
      serveUrl,
      id: job.compositionId,
      inputProps: job.inputProps,
      browserExecutable,
      chromiumOptions,
      logLevel: "error",
    });
    log.timings.selectMs = Math.round(performance.now() - tSelect);

    const settings = resolveRenderSettings(job.quality, composition, job.overrides);
    log.settings = settings;
    for (const w of settings.warnings) say(`warning: ${w}`);
    const comp = { ...composition, ...settings.composition };
    const frames = framesForJob(job, comp.durationInFrames);
    const track = job.still === undefined ? job.audio : undefined;
    if (track && !existsSync(track.file)) throw new Error(`Sound track not found: ${track.file}`);
    log.frames = { expected: frames.length };

    const isStill = job.still !== undefined;
    const output = path.resolve(
      job.output ?? `out/renders/${job.compositionId}-${job.quality}${isStill ? `-f${job.still}.png` : ".mp4"}`,
    );
    mkdirSync(path.dirname(output), { recursive: true });
    say(
      `Rendering ${job.compositionId} [${job.quality}] ${settings.output.width}x${settings.output.height} @ ${comp.fps} fps, ` +
        `${frames.length} frame(s), gl=${gl}, concurrency=${settings.concurrency} → ${path.relative(process.cwd(), output)}`,
    );

    sampler = startResourceSampler();
    const tRender = performance.now();
    const slow: { frame: number; ms: number }[] = [];
    if (isStill) {
      await renderStill({
        serveUrl,
        composition: comp,
        frame: job.still!,
        output,
        inputProps: job.inputProps,
        imageFormat: "png",
        scale: settings.scale,
        browserExecutable,
        chromiumOptions,
        logLevel: "error",
        overwrite: true,
      });
    } else {
      let lastPrint = 0;
      const result = await renderMedia({
        serveUrl,
        composition: comp,
        codec: settings.codec,
        outputLocation: output,
        inputProps: job.inputProps,
        imageFormat: settings.imageFormat,
        jpegQuality: settings.jpegQuality,
        crf: settings.crf,
        x264Preset: settings.x264Preset,
        pixelFormat: settings.pixelFormat,
        colorSpace: settings.colorSpace,
        scale: settings.scale,
        muted: job.muted || !!track,
        frameRange: job.frameRange ?? null,
        concurrency: settings.concurrency,
        browserExecutable,
        chromiumOptions,
        logLevel: "error",
        overwrite: true,
        onProgress: (p) => {
          options.onProgress?.({
            renderedFrames: p.renderedFrames,
            encodedFrames: p.encodedFrames,
            totalFrames: frames.length,
            progress: p.progress,
          });
          const now = performance.now();
          if (!options.quiet && now - lastPrint > 5000) {
            lastPrint = now;
            console.log(`  ${p.renderedFrames}/${frames.length} rendered, ${p.encodedFrames} encoded (${Math.round(p.progress * 100)} %)`);
          }
        },
      });
      for (const f of result.slowestFrames.slice(0, 5)) slow.push({ frame: f.frame, ms: Math.round(f.time) });
      if (track) muxAudio({ video: output, audio: track.file, output, bitrate: track.bitrate, offset: frames[0]! / comp.fps });
    }
    const renderMs = performance.now() - tRender;
    log.resources = sampler.stop();
    sampler = null;
    log.timings.renderMs = Math.round(renderMs);
    log.frames.renderFps = Math.round((frames.length / (renderMs / 1000)) * 100) / 100;
    if (slow.length) log.slowestFrames = slow;

    const tValidate = performance.now();
    const probe = ffprobePath ? probeMedia(output, { countFrames: !isStill }) : undefined;
    log.output = { path: path.relative(process.cwd(), output), sizeBytes: probe?.sizeBytes ?? 0, probe };
    const issues = probe
      ? validateOutput(probe, {
          width: settings.output.width,
          height: settings.output.height,
          ...(isStill
            ? {}
            : {
                fps: comp.fps,
                frames: frames.length,
                durationSec: frames.length / comp.fps,
                codec: "h264",
                pixFmt: settings.pixelFormat,
                colorSpace: settings.colorSpace,
                ...(track ? { requireAudio: true, maxAvDriftSec: 0.05 } : {}),
              }),
        })
      : [];
    log.validation = { issues };
    if (options.verifyFrameCode && !isStill) {
      log.validation.frameCode = await verifyFrameCodes(output, frames);
    }
    log.timings.validateMs = Math.round(performance.now() - tValidate);
    const frameCodeOk = log.validation.frameCode ? log.validation.frameCode.ok : true;
    log.status = issues.length === 0 && frameCodeOk ? "ok" : "failed";
    if (log.status === "failed") {
      log.error = {
        message: [
          ...issues.map((i) => i.message),
          ...(frameCodeOk ? [] : ["Frame code check failed (missing, duplicated or unreadable frames)."]),
        ].join(" "),
      };
    }
  } catch (err) {
    if (sampler) log.resources = sampler.stop();
    const e = err as Error & { frame?: number };
    log.status = "failed";
    log.error = { name: e.name, message: e.message, stack: e.stack, frame: e.frame ?? null };
  }
  log.timings.totalMs = Math.round(performance.now() - t0);

  if (options.logDir !== null) {
    const dir = path.resolve(options.logDir ?? DEFAULT_LOG_DIR);
    mkdirSync(dir, { recursive: true });
    const file = path.join(dir, `${log.startedAt.replace(/[:.]/g, "-")}-${job.compositionId}-${job.quality}.json`);
    log.logFile = path.relative(process.cwd(), file);
    writeFileSync(file, JSON.stringify(log, null, 2));
  }
  return log;
}

/** One-paragraph human summary of a render log. */
export function summarizeRenderLog(log: RenderLog): string {
  const lines = [`${log.status === "ok" ? "OK" : "FAILED"}  ${log.job.compositionId} [${log.job.quality}]`];
  if (log.settings) lines.push(`  output    ${log.settings.output.width}x${log.settings.output.height}, crf ${log.settings.crf}, ${log.settings.imageFormat}`);
  if (log.frames?.renderFps !== undefined) lines.push(`  speed     ${log.frames.expected} frames in ${(log.timings.renderMs! / 1000).toFixed(1)} s = ${log.frames.renderFps} fps`);
  if (log.resources) {
    const r = log.resources;
    lines.push(`  memory    peak ${r.peakRssMb.total} MB (browser ${r.peakRssMb.browser}, encoder ${r.peakRssMb.encoder}, node ${r.peakRssMb.node}); CPU ${r.meanCpuPercent ?? "n/a"} %`);
  }
  if (log.output) lines.push(`  file      ${log.output.path} (${(log.output.sizeBytes / 1e6).toFixed(2)} MB)`);
  const fc = log.validation?.frameCode;
  if (fc) lines.push(`  frames    ${fc.ok ? "complete" : "PROBLEM"}: ${fc.decoded} decoded, missing ${fc.missing.length}, duplicated ${fc.duplicated.length}, unreadable ${fc.unreadable.length}`);
  if (log.error) lines.push(`  error     ${log.error.message}`);
  if (log.logFile) lines.push(`  log       ${log.logFile}`);
  return lines.join("\n");
}
