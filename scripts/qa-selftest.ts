/**
 * QA self-test: renders intentionally defective videos and checks that every detector reports what
 * it should, and nothing else (false positives count as failures).
 *
 *   npm run qa:selftest                       # full matrix (~2-3 min on 4 vCPU)
 *   npm run qa:selftest -- --only black,audio # cases whose id contains one of the words
 *   npm run qa:selftest -- --reuse            # reuse videos already in out/qa-selftest/videos
 *   npm run qa:selftest -- --evidence docs/evidence/qa   # also write the matrix + sample artifacts there
 *
 * Videos come from the Core-QA-TestPattern composition (real renders through the normal pipeline)
 * and from FFmpeg edits of the clean render (dropped/duplicated frames, wrong format, audio tracks).
 * Camera paths are synthetic samples; layout boxes are measured in the render browser.
 */
import { copyFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { checkCameraPath, type CameraSample } from "../core/qa/camera-check";
import { mergeThresholds, QaContextSchema, type QaContextInput } from "../core/qa/config";
import type { QaTestPatternProps } from "../core/qa/components/QaTestPattern";
import type { LayoutBox } from "../core/qa/layout-check";
import { scanStaticAssets } from "../core/qa/node/assets";
import { compareRenders } from "../core/qa/node/compare";
import { collectLayoutBoxes } from "../core/qa/node/layout";
import { runQa, type QaReport } from "../core/qa/node/run-qa";
import type { QaCheckId, QaIssue, QaSeverity } from "../core/qa/types";
import { resolveBinary, runBinary } from "../core/render/node/environment";
import { bundleStudio, runRender } from "../core/render/node/render";

const { values } = parseArgs({
  options: {
    only: { type: "string" },
    reuse: { type: "boolean" },
    out: { type: "string", default: "out/qa-selftest" },
    evidence: { type: "string" },
  },
});
const OUT = path.resolve(values.out!);
const VIDEOS = path.join(OUT, "videos");
mkdirSync(VIDEOS, { recursive: true });
const ffmpeg = resolveBinary("ffmpeg");

// ---------------------------------------------------------------------------------------------
// Video sources
// ---------------------------------------------------------------------------------------------

const W = 720;
const H = 1280;
const FPS = 30;
const FRAMES = 120;
const DURATION = FRAMES / FPS;
const X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"];

let serveUrl: string | null = null;
async function getServeUrl(): Promise<string> {
  if (!serveUrl) {
    const b = await bundleStudio();
    console.log(`bundled in ${b.ms} ms`);
    serveUrl = b.serveUrl;
  }
  return serveUrl;
}

const built = new Map<string, Promise<string>>();
/** Builds a video once per run (or reuses it from disk with --reuse). */
function video(name: string, build: (file: string) => Promise<void>): () => Promise<string> {
  return () => {
    if (!built.has(name)) {
      built.set(
        name,
        (async () => {
          const file = path.join(VIDEOS, `${name}.mp4`);
          if (!(values.reuse && existsSync(file))) {
            const t0 = performance.now();
            await build(file);
            console.log(`  built ${name}.mp4 in ${Math.round(performance.now() - t0)} ms`);
          }
          return file;
        })(),
      );
    }
    return built.get(name)!;
  };
}

/** Real render of the QA test pattern at preview quality (720x1280, 120 frames, 30 fps). */
const pattern = (name: string, props: QaTestPatternProps) =>
  video(name, async (file) => {
    const log = await runRender({
      job: { compositionId: "Core-QA-TestPattern", quality: "preview", output: file, inputProps: props },
      serveUrl: await getServeUrl(),
      logDir: null,
      quiet: true,
    });
    if (log.status !== "ok") throw new Error(`render ${name} failed: ${log.error?.message}`);
  });

const ff = (args: string[]) => runBinary(ffmpeg, ["-y", "-v", "error", ...args], { maxBuffer: 64 * 1024 * 1024 });

/** FFmpeg edit of another source video. */
const derived = (name: string, source: () => Promise<string>, args: (src: string, out: string) => string[]) =>
  video(name, async (file) => {
    ff(args(await source(), file));
  });

const clean = pattern("clean", {});
const cleanAgain = pattern("clean-rerender", {});
const withAudio = (name: string, expr: string, seconds = DURATION) =>
  derived(name, clean, (src, out) => ["-i", src, "-f", "lavfi", "-i", `aevalsrc=${expr}:s=48000:d=${seconds}`, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out]);
const TONE = "0.25*sin(2*PI*440*t)";

// ---------------------------------------------------------------------------------------------
// Cases
// ---------------------------------------------------------------------------------------------

interface Expectation {
  check: QaCheckId;
  severity: QaSeverity;
  /** Approximate frame range; matched when the found range overlaps it (±2 frames). */
  frames?: [number, number];
  /** Approximate seconds range (±0.15 s). */
  seconds?: [number, number];
  /** Case-insensitive regex the message must match (distinguishes findings of the same check). */
  match?: string;
  note?: string;
}

interface Case {
  id: string;
  group: "picture" | "frames" | "format" | "audio" | "layout" | "camera" | "assets" | "config";
  title: string;
  /** What the case proves. */
  intent: string;
  expect: Expectation[];
  /** Video-based case: QA context and optional layout props. */
  video?: () => Promise<string>;
  context?: QaContextInput;
  layoutProps?: QaTestPatternProps;
  /** Pure case (no video): returns issues directly. */
  pure?: () => QaIssue[];
}

const base = (extra: QaContextInput = {}): QaContextInput => ({
  frameCode: true,
  ...extra,
  expected: { width: W, height: H, fps: FPS, frames: FRAMES, ...extra.expected },
});

/** Smooth orbit, optionally with defects. */
function orbit(defects: { jumpAt?: number; snapAt?: number; nanAt?: number; fovAt?: number } = {}): CameraSample[] {
  return Array.from({ length: FRAMES }, (_, f) => {
    const theta = f * 0.02;
    // The snap turns the camera (look direction) by 90° without moving it.
    const yaw = theta + (defects.snapAt !== undefined && f >= defects.snapAt ? Math.PI / 2 : 0);
    const shift = defects.jumpAt !== undefined && f >= defects.jumpAt ? 2 : 0;
    const position: [number, number, number] = [5 * Math.sin(theta) + shift, 1.2, 5 * Math.cos(theta)];
    const quaternion: [number, number, number, number] = [0, Math.sin(yaw / 2), 0, Math.cos(yaw / 2)];
    if (f === defects.nanAt) position[1] = Number.NaN;
    const fov = defects.fovAt !== undefined && f >= defects.fovAt ? 50 : 35;
    return { frame: f, position, quaternion, fov };
  });
}
const thresholds = () => mergeThresholds([]).thresholds;

const CASES: Case[] = [
  // Picture ------------------------------------------------------------------------------------
  { id: "clean", group: "picture", title: "Clean control render", intent: "No false positives on continuous motion.", video: clean, context: base(), expect: [] },
  {
    id: "black-undeclared",
    group: "picture",
    title: "8 black frames (40-47)",
    intent: "Black frames are an error when not declared.",
    video: pattern("black", { black: [40, 47] }),
    context: base(),
    expect: [{ check: "black-frames", severity: "error", frames: [40, 47] }],
  },
  {
    id: "black-declared",
    group: "picture",
    title: "Same video, black declared intentional",
    intent: "A declared fade/black hold is reported as intentional, not as a defect.",
    video: pattern("black", { black: [40, 47] }),
    context: base({ intentional: { black: [[40, 47]] } }),
    expect: [{ check: "black-frames", severity: "intentional", frames: [40, 47] }],
  },
  {
    id: "freeze-undeclared",
    group: "picture",
    title: "Animation stall: content frozen 30-59, then jumps",
    intent: "A 1 s freeze is a warning (could be deliberate); the jump after it is an undeclared cut.",
    video: pattern("freeze", { freeze: [30, 59] }),
    context: base(),
    expect: [
      { check: "frozen-frames", severity: "warning", frames: [30, 59] },
      { check: "discontinuity", severity: "warning", frames: [60, 60] },
    ],
  },
  {
    id: "freeze-declared",
    group: "picture",
    title: "Same video, static shot + cut declared",
    intent: "A deliberately static shot is not a failure.",
    video: pattern("freeze", { freeze: [30, 59] }),
    context: base({ intentional: { static: [[30, 59]], cuts: [60] } }),
    expect: [
      { check: "frozen-frames", severity: "intentional", frames: [30, 59] },
      { check: "discontinuity", severity: "intentional", frames: [60, 60] },
    ],
  },
  {
    id: "flicker",
    group: "picture",
    title: "Strobing exposure on frames 60-75",
    intent: "Alternating brightness is detected as flicker.",
    video: pattern("flicker", { flicker: [60, 75] }),
    context: base(),
    expect: [{ check: "flicker", severity: "error", frames: [60, 75] }],
  },
  {
    id: "flicker-local",
    group: "picture",
    title: "One small block blinks on frames 60-75",
    intent: "Flicker in 2 % of the picture is found although the frame brightness hardly changes.",
    video: pattern("flicker-local", { localFlicker: [60, 75] }),
    context: base(),
    expect: [{ check: "flicker", severity: "error", frames: [60, 75], match: "^Local flicker" }],
  },
  {
    id: "flicker-local-declared",
    group: "picture",
    title: "Same video, blinking declared intentional",
    intent: "Deliberate blinking is reported as intentional.",
    video: pattern("flicker-local", { localFlicker: [60, 75] }),
    context: base({ intentional: { flicker: [[60, 75]] } }),
    expect: [{ check: "flicker", severity: "intentional", frames: [60, 75] }],
  },
  {
    id: "flicker-colour",
    group: "picture",
    title: "Red/green strobe of equal brightness on frames 60-75",
    intent: "Colour flicker is found without a brightness change.",
    video: pattern("flicker-colour", { colorFlicker: [60, 75] }),
    context: base(),
    expect: [{ check: "flicker", severity: "error", frames: [60, 75], match: "colour by" }],
  },
  {
    id: "glitch",
    group: "picture",
    title: "One corrupted frame (50)",
    intent: "A single-frame glitch is an error, distinguished from a cut.",
    video: pattern("glitch", { glitchFrame: 50 }),
    context: base(),
    expect: [{ check: "discontinuity", severity: "error", frames: [50, 50] }],
  },
  {
    id: "cut-undeclared",
    group: "picture",
    title: "Hard cut at frame 70, not declared",
    intent: "An unexpected cut is a warning.",
    video: pattern("cut", { cutAt: 70 }),
    context: base(),
    expect: [{ check: "discontinuity", severity: "warning", frames: [70, 70] }],
  },
  {
    id: "cut-declared",
    group: "picture",
    title: "Same video, cut declared",
    intent: "A declared cut is intentional.",
    video: pattern("cut", { cutAt: 70 }),
    context: base({ intentional: { cuts: [70] } }),
    expect: [{ check: "discontinuity", severity: "intentional", frames: [70, 70] }],
  },
  // Frame completeness ---------------------------------------------------------------------------
  {
    id: "dropped-frames",
    group: "frames",
    title: "Frames 40-42 removed (117 frames)",
    intent: "Frame code proves which frames are missing; the frame count check fails too.",
    video: derived("dropped", clean, (src, out) => ["-i", src, "-vf", "select='not(between(n\\,40\\,42))',setpts=N/FRAME_RATE/TB", ...X264, "-an", out]),
    context: base(),
    expect: [
      { check: "missing-frames", severity: "error", frames: [40, 42] },
      { check: "format", severity: "error", match: "^117 frames", note: "frame count" },
      { check: "format", severity: "error", match: "^duration", note: "duration" },
    ],
  },
  {
    id: "duplicated-frames-code",
    group: "frames",
    title: "Frames 40-42 replaced by copies of 39 (frame code)",
    intent: "Frame code finds the duplicates and the frames they replaced.",
    video: derived("duplicated", clean, (src, out) => ["-i", src, "-filter_complex", "[0:v]split[a][b];[a][b]freezeframes=first=40:last=42:replace=39[v]", "-map", "[v]", ...X264, "-an", out]),
    context: base(),
    expect: [
      { check: "missing-frames", severity: "error", frames: [40, 42], match: "missing", note: "missing" },
      { check: "missing-frames", severity: "error", match: "more than once: 39", note: "duplicated" },
    ],
  },
  {
    id: "duplicated-frames-motion",
    group: "frames",
    title: "Same video analysed without frame code",
    intent: "Without a frame code, repeated frames inside motion are still flagged (stutter).",
    video: derived("duplicated", clean, (src, out) => ["-i", src, "-filter_complex", "[0:v]split[a][b];[a][b]freezeframes=first=40:last=42:replace=39[v]", "-map", "[v]", ...X264, "-an", out]),
    context: { expected: { width: W, height: H, fps: FPS, frames: FRAMES } },
    expect: [{ check: "missing-frames", severity: "warning", frames: [39, 42] }],
  },
  // Format -----------------------------------------------------------------------------------
  {
    id: "wrong-resolution",
    group: "format",
    title: "Encoded at 718x1276 instead of 720x1280",
    intent: "Resolution mismatch is an error.",
    video: derived("wrong-resolution", clean, (src, out) => ["-i", src, "-vf", "scale=718:1276:flags=bicubic", ...X264, "-an", out]),
    context: base(),
    expect: [
      { check: "format", severity: "error", match: "^width 718", note: "width" },
      { check: "format", severity: "error", match: "^height 1276", note: "height" },
    ],
  },
  {
    id: "wrong-fps",
    group: "format",
    title: "Same 120 frames retimed to 25 fps",
    intent: "Frame-rate mismatch (and the resulting duration) is an error.",
    video: derived("wrong-fps", clean, (src, out) => ["-i", src, "-vf", "setpts=N/25/TB", "-r", "25", ...X264, "-an", out]),
    context: base(),
    expect: [
      { check: "format", severity: "error", match: "^frame rate 25", note: "fps" },
      { check: "format", severity: "error", match: "^duration 4\\.8", note: "duration" },
    ],
  },
  {
    id: "short-duration",
    group: "format",
    title: "Truncated to 100 frames",
    intent: "A truncated render fails duration, frame count and frame completeness.",
    video: derived("short", clean, (src, out) => ["-i", src, "-frames:v", "100", ...X264, "-an", out]),
    context: base(),
    expect: [
      { check: "format", severity: "error", match: "^100 frames", note: "frame count" },
      { check: "format", severity: "error", match: "^duration 3\\.3", note: "duration" },
      { check: "missing-frames", severity: "error", frames: [100, 119], match: "20 frame\\(s\\) missing" },
    ],
  },
  // Audio --------------------------------------------------------------------------------------
  {
    id: "audio-clean",
    group: "audio",
    title: "440 Hz tone at -12 dBFS peak, full length",
    intent: "No false positives on healthy audio (loudness reported as info).",
    video: withAudio("audio-clean", TONE),
    context: base({ expected: { requireAudio: true } }),
    expect: [{ check: "audio-loudness", severity: "info" }],
  },
  {
    id: "audio-gap",
    group: "audio",
    title: "Tone with 1.5 s of silence (1.5-3.0 s)",
    intent: "A gap in the audio is a warning.",
    video: withAudio("audio-gap", `${TONE}*not(between(t\\,1.5\\,3.0))`),
    context: base(),
    expect: [
      { check: "audio-silence", severity: "warning", seconds: [1.5, 3.0] },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-gap-declared",
    group: "audio",
    title: "Same audio, pause declared",
    intent: "A deliberate pause in narration/music is intentional.",
    video: withAudio("audio-gap", `${TONE}*not(between(t\\,1.5\\,3.0))`),
    context: base({ intentional: { silence: [[1.5, 3.0]] } }),
    expect: [
      { check: "audio-silence", severity: "intentional", seconds: [1.5, 3.0] },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-clipped",
    group: "audio",
    title: "Tone driven into hard clipping (gain 1.6, clipped at ±1)",
    intent: "Clipped samples are an error; the true peak above -1 dBTP is a warning.",
    video: withAudio("audio-clipped", "clip(1.6*sin(2*PI*440*t)\\,-1\\,1)"),
    context: base(),
    expect: [
      { check: "audio-clipping", severity: "error", match: "clipping event" },
      { check: "audio-clipping", severity: "warning", match: "true peak", note: "true peak" },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-clipped-one-channel",
    group: "audio",
    title: "Clipping in the right channel only",
    intent: "Channels are checked separately: averaging them would hide the clipping.",
    video: withAudio("audio-clipped-right", `${TONE}|clip(1.6*sin(2*PI*440*t)\\,-1\\,1)`),
    context: base(),
    expect: [
      { check: "audio-clipping", severity: "error", match: "right channel" },
      { check: "audio-clipping", severity: "warning", match: "true peak", note: "true peak" },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-opposite-phase",
    group: "audio",
    title: "Channels in opposite phase",
    intent: "The track is audible on headphones, so it is not silence, but it disappears on a phone speaker.",
    video: withAudio("audio-opposite-phase", `${TONE}|-1*${TONE}`),
    context: base(),
    expect: [
      { check: "audio-stereo", severity: "error", match: "cancel" },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-dead-channel",
    group: "audio",
    title: "Sound in the left channel only",
    intent: "A silent channel is a warning.",
    video: withAudio("audio-dead-channel", `${TONE}|0`),
    context: base(),
    expect: [
      { check: "audio-stereo", severity: "warning", match: "right channel" },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-loudness-target",
    group: "audio",
    title: "Quieter than the delivery loudness",
    intent: "A project that declares its loudness gets an error when the video misses it.",
    video: withAudio("audio-quiet", `0.2*${TONE}`),
    context: base({ expected: { lufs: -14 } }),
    expect: [
      { check: "audio-loudness", severity: "error", match: "expected -14" },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-av-mismatch",
    group: "audio",
    title: "3.0 s of audio on a 4.0 s video",
    intent: "Audio/video duration mismatch is an error.",
    video: withAudio("audio-short", TONE, 3),
    context: base(),
    expect: [
      { check: "av-duration", severity: "error" },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-silent-track",
    group: "audio",
    title: "Audio track present but digitally silent",
    intent: "A silent track is an error (e.g. muted export).",
    video: withAudio("audio-silent", "0"),
    context: base(),
    expect: [
      { check: "audio-silence", severity: "error", seconds: [0, 4] },
      { check: "audio-loudness", severity: "info" },
    ],
  },
  {
    id: "audio-missing",
    group: "audio",
    title: "No audio stream, project requires audio",
    intent: "Missing required audio is an error.",
    video: clean,
    context: base({ expected: { requireAudio: true } }),
    expect: [{ check: "audio-presence", severity: "error" }],
  },
  // Layout -------------------------------------------------------------------------------------
  {
    id: "layout-clean",
    group: "layout",
    title: "Title and caption inside the safe area, caption fits",
    intent: "No false positives from measured layout.",
    video: clean,
    context: base(),
    layoutProps: {},
    expect: [],
  },
  {
    id: "layout-defects",
    group: "layout",
    title: "Title pushed off-frame, caption text overflows its box",
    intent: "Safe-zone violations and typography overflow are measured in the render browser.",
    video: clean,
    context: base(),
    layoutProps: { textOverflow: true, outsideSafeArea: true },
    expect: [
      { check: "layout-safe-area", severity: "error", frames: [0, 0], match: '^"title" leaves the frame at frame 0 \\(left by 204 px\\)', note: "title, x = -60 vs safe 144" },
      { check: "layout-safe-area", severity: "error", frames: [60, 60], match: '^"title"', note: "title" },
      { check: "layout-overflow", severity: "error", frames: [0, 0], match: '"caption"', note: "caption" },
      { check: "layout-overflow", severity: "error", frames: [60, 60], match: '"caption"', note: "caption" },
    ],
  },
  // Camera (synthetic samples through the camera QA hook) ------------------------------------------
  {
    id: "camera-clean",
    group: "camera",
    title: "Smooth orbit, 120 samples",
    intent: "No false positives on a smooth camera path.",
    pure: () => checkCameraPath(orbit(), FPS, thresholds()),
    expect: [],
  },
  {
    id: "camera-defects",
    group: "camera",
    title: "FOV snap at 30, position jump at 60, 90° rotation snap at 90, NaN at 100",
    intent: "Camera transform discontinuities and invalid values are errors.",
    pure: () => checkCameraPath(orbit({ fovAt: 30, jumpAt: 60, snapAt: 90, nanAt: 100 }), FPS, thresholds()),
    expect: [
      { check: "camera", severity: "error", frames: [30, 30], match: "fov-rate", note: "fov" },
      { check: "camera", severity: "error", frames: [60, 60], match: "discontinuity", note: "position" },
      { check: "camera", severity: "error", frames: [90, 90], match: "rotation-discontinuity", note: "rotation" },
      { check: "camera", severity: "error", frames: [100, 100], match: "NaN", note: "NaN" },
    ],
  },
  {
    id: "camera-declared-cut",
    group: "camera",
    title: "Position jump at 60 declared as a cut",
    intent: "A camera cut declared in intentional.cuts is not a discontinuity.",
    pure: () => checkCameraPath(orbit({ jumpAt: 60 }), FPS, thresholds(), QaContextSchema.parse({ intentional: { cuts: [60] } })),
    expect: [],
  },
  // Assets -------------------------------------------------------------------------------------
  {
    id: "assets-fixture",
    group: "assets",
    title: "Fixture with one present, one missing and one dynamic staticFile()",
    intent: "Missing assets are errors; dynamic references are flagged for render-time checking.",
    pure: () => scanStaticAssets([path.resolve("core/qa/__fixtures__/assets/src")], path.resolve("core/qa/__fixtures__/assets/public")).issues,
    expect: [
      { check: "assets", severity: "error", match: "missing-on-purpose\\.png", note: "missing-on-purpose.png" },
      { check: "assets", severity: "info", match: "FixtureScene\\.ts:11", note: "dynamic" },
    ],
  },
  {
    id: "assets-repo",
    group: "assets",
    title: "Real scan of core/, styles/, projects/, src/",
    intent: "The repository itself references no missing asset (comments are ignored).",
    pure: () => scanStaticAssets(["core", "styles", "projects", "src"].map((d) => path.resolve(d))).issues,
    expect: [],
  },
  // Configuration --------------------------------------------------------------------------------
  {
    id: "style-thresholds",
    group: "config",
    title: "Freeze video, Style Pack allows 1.5 s holds (+ one typo key)",
    intent: "Style Pack thresholds change the verdict; unknown keys are reported, not silently ignored.",
    video: pattern("freeze", { freeze: [30, 59] }),
    context: base({ styleId: "test-slow", styleThresholds: { "frozen.minRunSeconds": 1.5, "frozen.minRunSecs": 2 }, intentional: { cuts: [60] } }),
    expect: [
      { check: "frozen-frames", severity: "info", frames: [30, 59], note: "brief hold below threshold" },
      { check: "discontinuity", severity: "intentional", frames: [60, 60] },
      { check: "thresholds", severity: "warning", match: "frozen\\.minRunSecs", note: "unknown key" },
    ],
  },
  {
    id: "project-overrides-style",
    group: "config",
    title: "Same, but the project tightens it back to 0.5 s",
    intent: "Project overrides win over Style Pack thresholds.",
    video: pattern("freeze", { freeze: [30, 59] }),
    context: base({ styleId: "test-slow", styleThresholds: { "frozen.minRunSeconds": 1.5 }, thresholds: { "frozen.minRunSeconds": 0.5 }, intentional: { cuts: [60] } }),
    expect: [
      { check: "frozen-frames", severity: "warning", frames: [30, 59] },
      { check: "discontinuity", severity: "intentional", frames: [60, 60] },
    ],
  },
];

// ---------------------------------------------------------------------------------------------
// Matching
// ---------------------------------------------------------------------------------------------

const overlaps = (a: [number, number], b: [number, number], tol: number) => a[0] <= b[1] + tol && b[0] <= a[1] + tol;

function match(expect: Expectation[], issues: QaIssue[]) {
  const used = new Set<number>();
  const results = expect.map((e) => {
    const idx = issues.findIndex(
      (i, k) =>
        !used.has(k) &&
        i.check === e.check &&
        i.severity === e.severity &&
        (!e.frames || (i.frames && overlaps(i.frames, e.frames, 2))) &&
        (!e.seconds || (i.seconds && overlaps(i.seconds, e.seconds, 0.15))) &&
        (!e.match || new RegExp(e.match, "i").test(i.message)),
    );
    if (idx >= 0) used.add(idx);
    return { expectation: e, found: idx >= 0 ? issues[idx]! : null };
  });
  // Unexpected = errors/warnings nobody asked for (false positives). Info/intentional extras are listed only.
  const extra = issues.filter((_, k) => !used.has(k));
  const unexpected = extra.filter((i) => i.severity === "error" || i.severity === "warning");
  return { results, unexpected, otherFindings: extra.filter((i) => !unexpected.includes(i)) };
}

// ---------------------------------------------------------------------------------------------
// Run
// ---------------------------------------------------------------------------------------------

interface CaseResult {
  id: string;
  group: Case["group"];
  title: string;
  intent: string;
  ok: boolean;
  detected: number;
  expected: number;
  results: { expectation: Expectation; found: QaIssue | null }[];
  unexpected: QaIssue[];
  otherFindings: QaIssue[];
  qaStatus?: QaReport["status"];
  report?: string;
  ms: number;
}

const only = values.only?.split(",").map((s) => s.trim()).filter(Boolean);
const selected = CASES.filter((c) => !only || only.some((o) => c.id.includes(o) || c.group === o));
const t0 = performance.now();
const results: CaseResult[] = [];
const layoutCache = new Map<string, { boxes: LayoutBox[]; canvas: { width: number; height: number } }>();

for (const c of selected) {
  const tc = performance.now();
  let issues: QaIssue[];
  let report: QaReport | undefined;
  if (c.pure) {
    issues = c.pure();
  } else {
    const file = await c.video!();
    let layout;
    if (c.layoutProps) {
      const key = JSON.stringify(c.layoutProps);
      if (!layoutCache.has(key)) {
        const m = await collectLayoutBoxes({ serveUrl: await getServeUrl(), compositionId: "Core-QA-TestPattern", frames: [0, 60], inputProps: c.layoutProps });
        if (m.framesWithoutProbe.length) throw new Error(`no layout probe output at frames ${m.framesWithoutProbe.join(", ")}`);
        layoutCache.set(key, { boxes: m.boxes, canvas: m.canvas });
      }
      layout = layoutCache.get(key);
    }
    report = await runQa({ video: file, context: { label: c.id, ...c.context }, outDir: path.join(OUT, "reports", c.id), layout });
    issues = report.checks.flatMap((k) => k.issues);
  }
  const m = match(c.expect, issues);
  const detected = m.results.filter((r) => r.found).length;
  const ok = detected === c.expect.length && m.unexpected.length === 0;
  const res: CaseResult = {
    id: c.id,
    group: c.group,
    title: c.title,
    intent: c.intent,
    ok,
    detected,
    expected: c.expect.length,
    ...m,
    qaStatus: report?.status,
    report: report?.reportFiles?.html,
    ms: Math.round(performance.now() - tc),
  };
  results.push(res);
  console.log(`${ok ? "PASS" : "FAIL"} ${c.id.padEnd(26)} ${detected}/${c.expect.length} detected, ${m.unexpected.length} unexpected${report ? `, QA status ${report.status}` : ""}`);
  for (const r of m.results) if (!r.found) console.log(`     missed: ${r.expectation.check} ${r.expectation.severity} ${r.expectation.note ?? ""}`);
  for (const u of m.unexpected) console.log(`     unexpected ${u.severity}: [${u.check}] ${u.message}`);
}

// Render comparison tool -------------------------------------------------------------------------
interface CompareCase {
  id: string;
  title: string;
  ok: boolean;
  detail: string;
  result: Awaited<ReturnType<typeof compareRenders>>;
}
const compares: CompareCase[] = [];
if (!only || only.includes("compare")) {
  const diffDir = path.join(OUT, "compare");
  mkdirSync(diffDir, { recursive: true });
  const rerender = await compareRenders(await clean(), await cleanAgain(), { diffFile: path.join(diffDir, "clean-vs-rerender.png") });
  compares.push({
    id: "compare-rerender",
    title: "Clean render vs an independent re-render (determinism)",
    ok: rerender.compared === FRAMES && rerender.identical === FRAMES,
    detail: `${rerender.identical}/${rerender.compared} frames identical, min PSNR ${fmtPsnr(rerender.minPsnr)}`,
    result: rerender,
  });
  const glitch = await compareRenders(await clean(), await pattern("glitch", { glitchFrame: 50 })(), { diffFile: path.join(diffDir, "clean-vs-glitch.png") });
  const others = glitch.worst.slice(1);
  compares.push({
    id: "compare-glitch",
    title: "Clean render vs the glitch render",
    ok: glitch.worst[0]?.frame === 50 && others.every((w) => w.psnr > glitch.worst[0]!.psnr + 15),
    detail: `worst frame ${glitch.worst[0]?.frame} at ${fmtPsnr(glitch.worst[0]?.psnr ?? 0)}; next worst ${others.map((w) => `${w.frame} (${fmtPsnr(w.psnr)})`).join(", ") || "none"}; ${glitch.identical}/${glitch.compared} identical`,
    result: glitch,
  });
  for (const c of compares) console.log(`${c.ok ? "PASS" : "FAIL"} ${c.id.padEnd(26)} ${c.detail}`);
}

function fmtPsnr(p: number): string {
  return Number.isFinite(p) ? `${p.toFixed(1)} dB` : "∞ (identical)";
}

// Report ---------------------------------------------------------------------------------------
const totalMs = Math.round(performance.now() - t0);
const passed = results.filter((r) => r.ok).length + compares.filter((c) => c.ok).length;
const total = results.length + compares.length;
const summary = {
  createdAt: new Date().toISOString(),
  passed,
  total,
  totalMs,
  expectedFindings: results.reduce((s, r) => s + r.expected, 0),
  detectedFindings: results.reduce((s, r) => s + r.detected, 0),
  falsePositives: results.reduce((s, r) => s + r.unexpected.length, 0),
};
const json = { summary, cases: results, compares: compares.map(({ result, ...c }) => ({ ...c, worst: result.worst, identical: result.identical, compared: result.compared })) };
writeFileSync(path.join(OUT, "selftest-report.json"), JSON.stringify(json, null, 2));
const md = renderMarkdown();
writeFileSync(path.join(OUT, "selftest-report.md"), md);
console.log(`\n${passed}/${total} cases passed — ${summary.detectedFindings}/${summary.expectedFindings} expected findings detected, ${summary.falsePositives} false positives, ${(totalMs / 1000).toFixed(1)} s`);
console.log(`report: ${path.relative(process.cwd(), path.join(OUT, "selftest-report.md"))}`);

if (values.evidence) {
  const dir = path.resolve(values.evidence);
  mkdirSync(dir, { recursive: true });
  writeFileSync(path.join(dir, "selftest-report.json"), JSON.stringify(json, null, 2));
  writeFileSync(path.join(dir, "selftest-report.md"), md);
  const copy = (from: string, to: string) => existsSync(from) && copyFileSync(from, path.join(dir, to));
  copy(path.join(OUT, "reports/glitch/contact-sheet.jpg"), "glitch-contact-sheet.jpg");
  copy(path.join(OUT, "reports/freeze-undeclared/scenes.jpg"), "freeze-scenes.jpg");
  copy(path.join(OUT, "reports/audio-gap/waveform.png"), "audio-gap-waveform.png");
  copy(path.join(OUT, "reports/audio-clipped/waveform.png"), "audio-clipped-waveform.png");
  copy(path.join(OUT, "reports/black-undeclared/qa-report.md"), "sample-report-black.md");
  copy(path.join(OUT, "reports/clean/qa-report.md"), "sample-report-clean.md");
  copy(path.join(OUT, "compare/clean-vs-glitch.png"), "compare-clean-vs-glitch.png");
  console.log(`evidence written to ${path.relative(process.cwd(), dir)}`);
}
process.exit(passed === total ? 0 : 1);

function renderMarkdown(): string {
  const esc = (s: string) => s.replace(/\|/g, "\\|");
  const lines = [
    "# QA self-test report",
    "",
    `Generated ${summary.createdAt} by \`npm run qa:selftest\`. Every video below is a real render of`,
    "`Core-QA-TestPattern` (720x1280, 30 fps, 120 frames, preview preset) or an FFmpeg edit of it; camera",
    "cases use synthetic samples through `checkCameraPath`; layout boxes are measured in the render browser.",
    "",
    `**${passed}/${total} cases passed** — ${summary.detectedFindings}/${summary.expectedFindings} expected findings detected, ` +
      `${summary.falsePositives} unexpected errors/warnings (false positives). Total ${(totalMs / 1000).toFixed(1)} s.`,
    "",
    "A case passes when every expected finding is reported with the expected severity (and roughly the",
    "expected frames/seconds) and no other error or warning appears.",
    "",
    "| Result | Case | Defect | Expected → found | Unexpected | QA status |",
    "|---|---|---|---|---|---|",
    ...results.map((r) => {
      const exp = r.results.map((x) => `${x.found ? "✅" : "❌"} ${x.expectation.check}:${x.expectation.severity}`).join("<br>") || "nothing";
      return `| ${r.ok ? "PASS" : "**FAIL**"} | \`${r.id}\` | ${esc(r.title)} | ${exp} | ${r.unexpected.length ? r.unexpected.map((u) => esc(`${u.check}:${u.severity}`)).join("<br>") : "—"} | ${r.qaStatus ?? "pure"} |`;
    }),
    "",
    "## Render comparison",
    "",
    "| Result | Case | Detail |",
    "|---|---|---|",
    ...compares.map((c) => `| ${c.ok ? "PASS" : "**FAIL**"} | \`${c.id}\` | ${esc(c.detail)} |`),
    "",
    "## Findings per case",
    "",
  ];
  for (const r of results) {
    lines.push(`### ${r.ok ? "PASS" : "FAIL"} — \`${r.id}\`: ${r.title}`, "", r.intent, "");
    for (const x of r.results) {
      lines.push(`- ${x.found ? "✅" : "❌"} expected **${x.expectation.check} / ${x.expectation.severity}**${x.expectation.note ? ` (${x.expectation.note})` : ""}: ${x.found ? esc(x.found.message) : "not reported"}`);
    }
    for (const u of r.unexpected) lines.push(`- ⚠️ unexpected **${u.check} / ${u.severity}**: ${esc(u.message)}`);
    for (const o of r.otherFindings) lines.push(`- other ${o.check} / ${o.severity}: ${esc(o.message)}`);
    if (!r.results.length && !r.unexpected.length && !r.otherFindings.length) lines.push("- no findings");
    lines.push("");
  }
  return lines.join("\n");
}
