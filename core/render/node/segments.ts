/**
 * Node-only: renders a video in segments, several browsers at a time, and joins them without encoding again.
 *
 * Each finished segment is a file whose name holds its frames and a key: a fingerprint of everything its
 * picture depends on. A segment whose file exists is not rendered again. So a stopped render continues where
 * it was, a change of one scene renders that scene, and several machines can share a render through a folder
 * they all see.
 */
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readdirSync, renameSync, rmSync, statSync, utimesSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";
import { selectComposition } from "@remotion/renderer";
import { QUALITY_PRESETS, RenderJobSchema, resolveRenderSettings, type RenderJobInput } from "../presets";
import type { Segment } from "../segments";
import { resolveBinary, resolveBrowserExecutable, resolveGlBackend, runBinary } from "./environment";
import { probeMedia, validateOutput, type MediaProbe } from "./ffprobe";
import { runRender } from "./render";

const sha = (value: string) => createHash("sha256").update(value).digest("hex").slice(0, 16);
const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** What decides a picture besides its code: another browser build may draw slightly different pixels. */
export function renderEnvironmentKey(): string {
  const browser = resolveBrowserExecutable();
  const version = browser ? spawnSync(browser, ["--version"], { encoding: "utf8" }).stdout?.trim() : "remotion";
  return [version, resolveGlBackend(), process.arch].join(" ");
}

/**
 * Browsers to run side by side. Each gets one tab: Chrome draws WebGL for all tabs in one process, so a
 * second browser helps far more than a second tab (docs/RENDERING.md). Bounded by memory.
 */
export function defaultBrowsers(cores = os.availableParallelism(), freeBytes = os.freemem()): number {
  return Math.max(1, Math.min(cores, Math.floor(freeBytes / 2.5e9)));
}

export interface KeyedSegment extends Segment {
  /** Fingerprint of what the picture of these frames depends on. */
  key: string;
}

export interface SegmentedRenderOptions {
  serveUrl: string;
  /** Composition, quality, props and overrides. Sound is not part of it: put it on the joined file. */
  job: Pick<RenderJobInput, "compositionId" | "quality" | "inputProps" | "overrides">;
  segments: readonly KeyedSegment[];
  /** Joined video, without sound. Leave it out to only render segments, on a helper machine. */
  output?: string;
  /** Folder of the finished segments. */
  dir: string;
  /** Folder that several machines see. Segments are taken from it, claimed in it and delivered to it. */
  shared?: string;
  /** Render everything again: removes these segments here and in the shared folder first. */
  fresh?: boolean;
  browsers?: number;
  log?: (line: string) => void;
}

export interface SegmentedRenderResult {
  output?: string;
  probe?: MediaProbe;
  frames: { total: number; rendered: number; reused: number };
  segments: { total: number; rendered: number; reused: number };
  browsers: number;
  renderMs: number;
}

/** A claim whose owner has not touched it for this long belongs to a machine that stopped. */
const CLAIM_STALE_MS = 4 * 60_000;
const HEARTBEAT_MS = 30_000;

/** Time according to the disk that holds `dir`, which may differ from this machine's clock. */
function diskTime(dir: string): number {
  const probe = path.join(dir, `.time-${process.pid}-${Math.random().toString(36).slice(2)}`);
  writeFileSync(probe, "");
  try {
    return statSync(probe).mtimeMs;
  } finally {
    rmSync(probe, { force: true });
  }
}

/** Takes a claim file, or returns null when a running machine holds it. Two machines may rarely both win; they then deliver the same picture. */
export function claim(file: string, staleMs = CLAIM_STALE_MS): { release: () => void } | null {
  try {
    writeFileSync(file, `${os.hostname()} ${process.pid}\n`, { flag: "wx" });
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
    const held = statSync(file, { throwIfNoEntry: false });
    if (held && diskTime(path.dirname(file)) - held.mtimeMs < staleMs) return null;
    writeFileSync(file, `${os.hostname()} ${process.pid}\n`);
  }
  const beat = setInterval(() => {
    try {
      const now = new Date();
      utimesSync(file, now, now);
    } catch {
      // The folder may be gone for a moment; the next beat tries again.
    }
  }, HEARTBEAT_MS);
  beat.unref();
  return {
    release: () => {
      clearInterval(beat);
      rmSync(file, { force: true });
    },
  };
}

/** Copies so that nobody ever sees half a file under the final name. */
function deliver(from: string, to: string) {
  const tmp = `${to}.${process.pid}.tmp`;
  copyFileSync(from, tmp);
  renameSync(tmp, to);
}

/** Pictures in the file, counted without decoding them; the joined video is decoded and counted once at the end. */
const framesIn = (file: string): number => {
  try {
    return Number(runBinary(resolveBinary("ffprobe"), ["-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", file]).toString().trim()) || 0;
  } catch {
    return 0; // not a video: a damaged or half-copied file
  }
};

/** Puts segments one after the other. The pictures are copied, not encoded again. */
export function joinSegments(files: readonly { file: string; frames: number }[], fps: number, output: string): void {
  const list = `${output}.txt`;
  // The length is given because a file with B-frames may report one that is a frame off.
  const quoted = (f: string) => `'${path.resolve(f).split(path.sep).join("/").replace(/'/g, "'\\''")}'`;
  mkdirSync(path.dirname(path.resolve(output)), { recursive: true });
  writeFileSync(list, files.map((f) => `file ${quoted(f.file)}\nduration ${(f.frames / fps).toFixed(9)}\n`).join(""));
  try {
    runBinary(resolveBinary("ffmpeg"), ["-y", "-v", "error", "-nostdin", "-f", "concat", "-safe", "0", "-i", list, "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", output]);
  } finally {
    rmSync(list, { force: true });
  }
}

export async function renderSegmented(o: SegmentedRenderOptions): Promise<SegmentedRenderResult> {
  const say = o.log ?? console.log;
  const job = RenderJobSchema.parse(o.job);
  const gl = resolveGlBackend();
  const composition = await selectComposition({ serveUrl: o.serveUrl, id: job.compositionId, inputProps: job.inputProps, browserExecutable: resolveBrowserExecutable(), chromiumOptions: { gl }, logLevel: "error" });
  const settings = resolveRenderSettings(job.quality, composition, job.overrides);
  const { fps } = settings.composition;

  // The key of the caller covers the content; this adds how it is drawn and encoded.
  const how = JSON.stringify([job.compositionId, job.inputProps, { ...settings, concurrency: 0, warnings: [] }, QUALITY_PRESETS[job.quality], renderEnvironmentKey()]);
  const pieces = o.segments.map((s) => ({ ...s, frames: s.to - s.from + 1, name: `${String(s.from).padStart(6, "0")}-${String(s.to).padStart(6, "0")}-${sha(`${how}\0${s.key}`)}.mp4` }));
  type Piece = (typeof pieces)[number];
  const local = (p: Piece) => path.join(o.dir, p.name);
  const remote = (p: Piece) => path.join(o.shared!, p.name);
  mkdirSync(o.dir, { recursive: true });
  if (o.shared) mkdirSync(o.shared, { recursive: true });

  if (o.fresh) for (const p of pieces) for (const file of [local(p), ...(o.shared ? [remote(p)] : [])]) rmSync(file, { force: true });

  /** Whether the finished segment is here, after fetching it from the shared folder when it is there. */
  const present = (p: Piece): boolean => {
    if (existsSync(local(p))) {
      if (framesIn(local(p)) === p.frames) return true;
      rmSync(local(p), { force: true });
    }
    if (!o.shared || !existsSync(remote(p))) return false;
    if (!o.output) return true; // a helper only needs to know that it exists
    deliver(remote(p), local(p));
    if (framesIn(local(p)) === p.frames) return true;
    rmSync(local(p), { force: true });
    return false;
  };

  const total = pieces.reduce((n, p) => n + p.frames, 0);
  let open = pieces.filter((p) => !present(p));
  // A segment made here earlier is delivered too, so that the others do not render it.
  if (o.shared) for (const p of pieces) if (existsSync(local(p)) && !existsSync(remote(p))) deliver(local(p), remote(p));
  const reused = { segments: pieces.length - open.length, frames: total - open.reduce((n, p) => n + p.frames, 0) };
  const browsers = Math.max(1, Math.min(o.browsers ?? defaultBrowsers(), Math.max(1, open.length)));
  say(`${job.compositionId} [${job.quality}] ${settings.output.width}x${settings.output.height}: ${total} frames in ${pieces.length} segments, ${reused.segments} already rendered${open.length ? `, ${browsers} browser(s)` : ""}`);

  const t0 = performance.now();
  const done = { segments: 0, frames: 0 };
  let failure: Error | undefined;
  const busy = new Set<string>();
  const worker = async () => {
    while (!failure) {
      const next = open.find((p) => !busy.has(p.name));
      if (!next) return;
      busy.add(next.name);
      const held = o.shared ? claim(`${remote(next)}.claim`) : { release: () => undefined };
      if (!held) continue; // another machine renders it
      try {
        if (o.shared && present(next)) {
          open = open.filter((p) => p !== next);
          continue; // finished elsewhere since the last look
        }
        const tmp = path.join(o.dir, `part-${process.pid}-${next.name}`);
        const run = await runRender({
          serveUrl: o.serveUrl, composition, quiet: true, logDir: null,
          job: { ...job, output: tmp, muted: true, frameRange: [next.from, next.to], overrides: { ...job.overrides, concurrency: 1 } },
        });
        if (run.status !== "ok") {
          rmSync(tmp, { force: true });
          throw new Error(`Frames ${next.from}-${next.to}: ${run.error?.message ?? "unknown error"}`);
        }
        renameSync(tmp, local(next));
        if (o.shared) deliver(local(next), remote(next));
        open = open.filter((p) => p !== next);
        done.segments++;
        done.frames += next.frames;
        const seconds = (performance.now() - t0) / 1000;
        say(`  frames ${next.from}-${next.to} done, ${total - open.reduce((n, p) => n + p.frames, 0)}/${total} (${(done.frames / seconds).toFixed(2)} fps)`);
      } catch (error) {
        failure ??= error as Error;
      } finally {
        held.release();
      }
    }
  };
  for (;;) {
    busy.clear();
    await Promise.all(Array.from({ length: browsers }, worker));
    if (failure) throw failure;
    open = open.filter((p) => !present(p));
    if (!open.length || !o.output) break;
    say(`  waiting for ${open.length} segment(s) of other machines…`);
    await pause(10_000);
  }
  const result: SegmentedRenderResult = {
    frames: { total, rendered: done.frames, reused: total - done.frames },
    segments: { total: pieces.length, rendered: done.segments, reused: pieces.length - done.segments },
    browsers,
    renderMs: Math.round(performance.now() - t0),
  };
  if (!o.output) return result;

  joinSegments(pieces.map((p) => ({ file: local(p), frames: p.frames })), fps, o.output);
  const probe = probeMedia(o.output, { countFrames: true });
  const issues = validateOutput(probe, { ...settings.output, fps, frames: total, durationSec: total / fps, codec: "h264", pixFmt: settings.pixelFormat, colorSpace: settings.colorSpace });
  if (issues.length) throw new Error(`The joined video is wrong: ${issues.map((i) => i.message).join(" ")}`);
  // Older versions of the segments are of no use once the new ones make a whole video.
  const current = new Set(pieces.map((p) => p.name));
  for (const f of readdirSync(o.dir)) if (f.endsWith(".mp4") && !current.has(f)) rmSync(path.join(o.dir, f), { force: true });
  return { ...result, output: o.output, probe };
}
