/**
 * Node-only: runs the technical QA checks on a rendered video and writes a Markdown + HTML report.
 * Automated QA complements, never replaces, artistic review.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { marginSafeArea, type SafeArea } from "../../render/formats";
import { probeMedia, validateOutput, type MediaProbe } from "../../render/node/ffprobe";
import { representativeFrames, verifyFrameCodes } from "../../render/node/frames";
import { detectClipping, detectSilence, detectStereo } from "../audio-detectors";
import { checkCameraPath, type CameraSample } from "../camera-check";
import { mergeThresholds, QaContextSchema, type QaContext, type QaContextInput, type QaThresholds } from "../config";
import { checkLayout, type LayoutBox } from "../layout-check";
import { combineStatus, statusOf, type QaCheckId, type QaCheckResult, type QaIssue, type QaStatus } from "../types";
import { detectBlackFrames, detectDiscontinuities, detectFlicker, detectFrozenFrames, detectLocalFlicker, type FrameStats } from "../video-detectors";
import { analyzeAudio, type AudioAnalysis } from "./analyze-audio";
import { analyzeVideoFrames, FRAME_CODE_BAND_TOP } from "./analyze-video";
import { contactSheet, waveformImage } from "./images";
import { renderReportHtml, renderReportMarkdown } from "./report";

export interface QaRunOptions {
  video: string;
  context?: QaContextInput;
  /** Report directory; default out/qa/<video name>. */
  outDir?: string;
  /** Layout boxes measured with collectLayoutBoxes() (composition pixels). */
  layout?: { boxes: LayoutBox[]; canvas: { width: number; height: number }; safeArea?: SafeArea };
  /** Camera samples from the camera system (one per frame). */
  camera?: CameraSample[];
  /** Pre-computed asset issues from scanStaticAssets(). */
  assetIssues?: QaIssue[];
  /** Write contact sheet / thumbnails / waveform images. Default true. */
  artifacts?: boolean;
}

export interface QaReport {
  createdAt: string;
  video: string;
  label?: string;
  status: QaStatus;
  context: QaContext;
  thresholds: QaThresholds;
  thresholdSources: Record<string, string>;
  probe: MediaProbe;
  checks: QaCheckResult[];
  summary: { frames: number; fps: number; durationSec: number | null; audio: boolean };
  measurements: {
    meanLuma?: number;
    meanMotion?: number;
    audio?: { rmsDb: number; peak: number; loudness: AudioAnalysis["loudness"] };
  };
  artifacts: { contactSheet?: string; scenes?: string; waveform?: string };
  timingsMs: Record<string, number>;
  reportFiles?: { markdown: string; html: string; json: string };
}

const CHECK_ORDER: QaCheckId[] = [
  "format",
  "missing-frames",
  "black-frames",
  "frozen-frames",
  "flicker",
  "discontinuity",
  "audio-presence",
  "audio-silence",
  "audio-clipping",
  "audio-stereo",
  "audio-loudness",
  "av-duration",
  "camera",
  "layout-safe-area",
  "layout-overflow",
  "assets",
  "thresholds",
];

const r2 = (n: number) => Math.round(n * 100) / 100;
/** Level for messages: "-inf" for digital silence (JSON cannot hold -Infinity). */
const db = (n: number): string => (Number.isFinite(n) ? String(r2(n)) : n < 0 ? "-inf" : "n/a");

export async function runQa(options: QaRunOptions): Promise<QaReport> {
  const t0 = performance.now();
  const timings: Record<string, number> = {};
  const lap = (k: string, since: number) => (timings[k] = Math.round(performance.now() - since));
  const ctx = QaContextSchema.parse(options.context ?? {});
  const merged = mergeThresholds([
    { name: `style:${ctx.styleId ?? "unknown"}`, values: ctx.styleThresholds },
    { name: "project", values: ctx.thresholds },
  ]);
  const th = merged.thresholds;
  const issues: QaIssue[] = [];
  const ran = new Set<QaCheckId>();
  const skipped = new Map<QaCheckId, string>();
  for (const k of merged.unknownKeys) issues.push({ check: "thresholds", severity: "warning", message: `Unknown QA threshold key ignored: ${k}.` });
  ran.add("thresholds");

  // Format ------------------------------------------------------------------
  let t = performance.now();
  const probe = probeMedia(options.video, { countFrames: true });
  const v = probe.video;
  const fps = ctx.expected.fps ?? v?.fps ?? 30;
  const frameCount = v?.frames ?? 0;
  const formatIssues = validateOutput(probe, {
    width: ctx.expected.width,
    height: ctx.expected.height,
    fps: ctx.expected.fps,
    frames: ctx.expected.frames,
    durationSec: ctx.expected.durationSec ?? (ctx.expected.frames ? ctx.expected.frames / fps : undefined),
    durationToleranceSec: th.format.durationToleranceFrames / fps,
  });
  for (const f of formatIssues) {
    issues.push({ check: "format", severity: "error", message: f.message, measured: { expected: String(f.expected), actual: String(f.actual) } });
  }
  ran.add("format");
  lap("probe", t);

  // Picture -----------------------------------------------------------------
  t = performance.now();
  let stats: FrameStats[] = [];
  if (v) {
    const analysis = await analyzeVideoFrames(options.video, { excludeFrameCode: ctx.frameCode, flicker: th.flicker });
    stats = analysis.stats;
    const black = detectBlackFrames(stats, th, ctx);
    const strobe = detectFlicker(stats, th, ctx);
    const strobeFrames = new Set(strobe.flatMap((i) => Array.from({ length: i.frames![1] - i.frames![0] + 1 }, (_, k) => i.frames![0] + k)));
    const flicker = [...strobe, ...detectLocalFlicker(analysis.flickerTiles, th, ctx, strobeFrames, ctx.frameCode ? FRAME_CODE_BAND_TOP : 1)];
    const skip = new Set<number>();
    for (const i of [...black, ...flicker]) for (let f = i.frames![0] - 1; f <= i.frames![1] + 1; f++) skip.add(f);
    // Black runs are identical frames too; report them once, as black frames.
    const frozen = detectFrozenFrames(stats, fps, th, ctx).filter((f) => !black.some((b) => f.frames![0] >= b.frames![0] - 1 && f.frames![1] <= b.frames![1]));
    issues.push(...black, ...frozen, ...flicker, ...detectDiscontinuities(stats, th, ctx, skip));
    for (const c of ["black-frames", "frozen-frames", "flicker", "discontinuity"] as const) ran.add(c);
  }
  lap("picture", t);

  // Frame completeness ------------------------------------------------------
  t = performance.now();
  if (v) {
    if (ctx.frameCode) {
      const expectedFrames = [...Array(ctx.expected.frames ?? frameCount).keys()];
      const fc = await verifyFrameCodes(options.video, expectedFrames);
      if (fc.missing.length) {
        issues.push({ check: "missing-frames", severity: "error", message: `${fc.missing.length} frame(s) missing: ${summarizeList(fc.missing)}.`, frames: [fc.missing[0]!, fc.missing[fc.missing.length - 1]!] });
      }
      if (fc.duplicated.length) issues.push({ check: "missing-frames", severity: "error", message: `Frame(s) present more than once: ${summarizeList(fc.duplicated)}.` });
      if (fc.outOfOrder.length) issues.push({ check: "missing-frames", severity: "error", message: `Frames out of order at video positions ${summarizeList(fc.outOfOrder)}.` });
      if (fc.unreadable.length) issues.push({ check: "missing-frames", severity: "warning", message: `Frame code unreadable at video positions ${summarizeList(fc.unreadable)}.` });
      // Frozen-run duplicates are meaningless when the frame code proves completeness.
      for (let i = issues.length - 1; i >= 0; i--) {
        if (issues[i]!.check === "missing-frames" && issues[i]!.message.startsWith("Duplicated frame inside motion")) issues.splice(i, 1);
      }
    } else if (ctx.expected.frames && frameCount !== ctx.expected.frames) {
      issues.push({ check: "missing-frames", severity: "error", message: `${frameCount} frames decoded, ${ctx.expected.frames} expected.` });
    }
    ran.add("missing-frames");
  }
  lap("frames", t);

  // Audio -------------------------------------------------------------------
  t = performance.now();
  let audio: AudioAnalysis | undefined;
  if (probe.audio) {
    audio = await analyzeAudio(options.video, {
      clipLevel: th.audio.clipLevel,
      minClipRunSamples: th.audio.minClipRunSamples,
      channels: probe.audio.channels ?? undefined,
      durationHint: probe.audio.durationSec ?? probe.durationSec ?? 60,
    });
    issues.push(...detectSilence(audio, th, ctx), ...detectClipping(audio, th), ...detectStereo(audio, th));
    if (audio.loudness) {
      issues.push({
        check: "audio-loudness",
        severity: "info",
        message: `Integrated loudness ${db(audio.loudness.integratedLufs)} LUFS, true peak ${db(audio.loudness.truePeakDb)} dBTP, LRA ${db(audio.loudness.lra)} LU.`,
        measured: { integratedLufs: db(audio.loudness.integratedLufs), truePeakDb: db(audio.loudness.truePeakDb), lra: db(audio.loudness.lra) },
      });
      const target = ctx.expected.lufs;
      if (target !== undefined && !(Math.abs(audio.loudness.integratedLufs - target) <= th.audio.lufsTolerance)) {
        issues.push({ check: "audio-loudness", severity: "error", message: `Loudness is ${db(audio.loudness.integratedLufs)} LUFS, expected ${target} ± ${th.audio.lufsTolerance}.`, measured: { integratedLufs: db(audio.loudness.integratedLufs) } });
      }
      ran.add("audio-loudness");
    } else skipped.set("audio-loudness", "FFmpeg has no ebur128 filter");
    const vDur = v?.durationSec ?? (frameCount ? frameCount / fps : null);
    const aDur = probe.audio.durationSec ?? audio.durationSec;
    if (vDur !== null) {
      const drift = Math.abs(aDur - vDur);
      if (drift > th.av.maxDriftSeconds) {
        issues.push({ check: "av-duration", severity: "error", message: `Audio lasts ${r2(aDur)} s, video ${r2(vDur)} s (difference ${r2(drift)} s > ${th.av.maxDriftSeconds} s).`, measured: { audioSec: r2(aDur), videoSec: r2(vDur) } });
      }
      ran.add("av-duration");
    }
    for (const c of ["audio-presence", "audio-silence", "audio-clipping", "audio-stereo"] as const) ran.add(c);
  } else {
    if (ctx.expected.requireAudio) issues.push({ check: "audio-presence", severity: "error", message: "No audio stream, but the project requires audio." });
    ran.add("audio-presence");
    for (const c of ["audio-silence", "audio-clipping", "audio-stereo", "audio-loudness", "av-duration"] as const) skipped.set(c, "no audio stream");
  }
  lap("audio", t);

  // Camera, layout, assets (only when inputs are supplied) -------------------
  if (options.camera?.length) {
    issues.push(...checkCameraPath(options.camera, fps, th, ctx));
    ran.add("camera");
  } else skipped.set("camera", "no camera samples supplied");
  if (options.layout?.boxes.length) {
    const safe = options.layout.safeArea ?? marginSafeArea(options.layout.canvas.width, options.layout.canvas.height, 0.1);
    issues.push(...checkLayout(options.layout.boxes, options.layout.canvas, safe, th));
    ran.add("layout-safe-area");
    ran.add("layout-overflow");
  } else {
    skipped.set("layout-safe-area", "no layout measurements supplied");
    skipped.set("layout-overflow", "no layout measurements supplied");
  }
  if (options.assetIssues) {
    issues.push(...options.assetIssues);
    ran.add("assets");
  } else skipped.set("assets", "no asset scan supplied");

  // Results -----------------------------------------------------------------
  const checks: QaCheckResult[] = CHECK_ORDER.filter((c) => ran.has(c) || skipped.has(c)).map((check) => {
    if (!ran.has(check)) return { check, status: "skipped" as const, summary: skipped.get(check) ?? "not run", issues: [] };
    const own = issues.filter((i) => i.check === check);
    const status = statusOf(own);
    const counts = (["error", "warning", "intentional", "info"] as const)
      .map((s) => [s, own.filter((i) => i.severity === s).length] as const)
      .filter(([, n]) => n > 0)
      .map(([s, n]) => `${n} ${s}`);
    return { check, status, summary: counts.length ? counts.join(", ") : "no findings", issues: own };
  });
  const status = combineStatus(checks.filter((c) => c.status !== "skipped").map((c) => c.status));

  const outDir = path.resolve(options.outDir ?? path.join("out/qa", path.parse(options.video).name));
  mkdirSync(outDir, { recursive: true });
  const artifacts: QaReport["artifacts"] = {};
  t = performance.now();
  if (options.artifacts !== false && v && frameCount > 0) {
    const errorFrames = issues.filter((i) => i.severity === "error" && i.frames).map((i) => i.frames![0]);
    const sheetFrames = [...new Set([...representativeFrames(frameCount, 8), ...errorFrames.slice(0, 4)])].sort((a, b) => a - b);
    artifacts.contactSheet = path.relative(outDir, (await contactSheet(options.video, sheetFrames, path.join(outDir, "contact-sheet.jpg"), { fps, columns: 6, marks: errorFrames.map((f) => ({ frame: f, color: [235, 60, 60] })) })).file);
    const cuts = [0, ...issues.filter((i) => i.check === "discontinuity" && i.severity !== "error" && i.frames).map((i) => i.frames![0])];
    if (cuts.length > 1) {
      artifacts.scenes = path.relative(outDir, (await contactSheet(options.video, cuts, path.join(outDir, "scenes.jpg"), { fps, columns: Math.min(6, cuts.length) })).file);
    }
    if (audio) {
      const silence = issues.filter((i) => i.check === "audio-silence" && i.seconds).map((i) => i.seconds!);
      artifacts.waveform = path.relative(outDir, waveformImage(audio.envelope, audio.durationSec, path.join(outDir, "waveform.png"), { silence, clips: audio.clipEvents.map((c) => c.atSec) }));
    }
  }
  lap("artifacts", t);
  timings.total = Math.round(performance.now() - t0);

  const report: QaReport = {
    createdAt: new Date().toISOString(),
    video: path.relative(process.cwd(), path.resolve(options.video)),
    label: ctx.label,
    status,
    context: ctx,
    thresholds: th,
    thresholdSources: merged.sources,
    probe,
    checks,
    summary: { frames: frameCount, fps, durationSec: v?.durationSec ?? probe.durationSec, audio: !!probe.audio },
    measurements: {
      meanLuma: stats.length ? r2(stats.reduce((s, x) => s + x.meanLuma, 0) / stats.length) : undefined,
      meanMotion: stats.length > 1 ? r2(stats.slice(1).reduce((s, x) => s + (x.diffPrev ?? 0), 0) / (stats.length - 1)) : undefined,
      audio: audio ? { rmsDb: r2(audio.rmsDb), peak: r2(audio.peak), loudness: audio.loudness } : undefined,
    },
    artifacts,
    timingsMs: timings,
  };
  const files = { markdown: path.join(outDir, "qa-report.md"), html: path.join(outDir, "qa-report.html"), json: path.join(outDir, "qa-report.json") };
  writeFileSync(files.json, JSON.stringify(report, null, 2));
  writeFileSync(files.markdown, renderReportMarkdown(report));
  writeFileSync(files.html, renderReportHtml(report));
  report.reportFiles = {
    markdown: path.relative(process.cwd(), files.markdown),
    html: path.relative(process.cwd(), files.html),
    json: path.relative(process.cwd(), files.json),
  };
  return report;
}

function summarizeList(values: number[], max = 12): string {
  const shown = values.slice(0, max).join(", ");
  return values.length > max ? `${shown}, … (${values.length} total)` : shown;
}
