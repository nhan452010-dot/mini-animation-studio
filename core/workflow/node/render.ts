/** Node-only: renders a project's video, runs technical QA with what the storyboard says, and records both. */
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFileSync, createReadStream, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { syncAssets } from "../../assets/node/library";
import { mixdown, muxAudio } from "../../audio/node/mixdown";
import { scanStaticAssets } from "../../qa/node/assets";
import { collectLayoutBoxes } from "../../qa/node/layout";
import { runQa, type QaReport } from "../../qa/node/run-qa";
import { bundleStudio } from "../../render/node/render";
import { renderSegmented, type KeyedSegment } from "../../render/node/segments";
import { probeMedia, validateOutput } from "../../render/node/ffprobe";
import { QUALITY_PRESETS } from "../../render/presets";
import { planSegments } from "../../render/segments";
import { ENGINE_VERSION } from "../../version";
import { latestRender } from "../check";
import { mainCompositionId } from "../define";
import { RendersSchema, ReviewsSchema, type Gate, type RenderRecord, type Renders, type Reviews } from "../schemas";
import { blockersFor, type StepStatus } from "../steps";
import { projectSafeArea, timelineQaContext, type ProjectTimeline } from "../timeline";
import { pictureDigests, type PictureDigests } from "./fingerprint";
import { PROJECTS_DIR, reportProject, soundPath, type FullReport, type Studio } from "./load";

export type ProjectQuality = Extract<RenderRecord["quality"], "preview" | "production">;

/** Why a render cannot start: errors always; before the production render, every unfinished step. */
export function renderBlockers(report: FullReport, quality: ProjectQuality): string[] {
  const errors = report.issues.filter((i) => i.level === "error").map((i) => `${i.file}: ${i.message}`);
  if (errors.length || quality === "preview") {
    if (!errors.length && !report.timeline) return ["project.json, script.json and storyboard.json are needed first."];
    if (!errors.length && !report.data.disk.hasIndex) return ["index.ts is missing: build the scenes first."];
    return errors;
  }
  return blockersFor(report.steps, "production").map((s: StepStatus) => `${s.title}: ${s.state}, ${s.note}`);
}

const hashFile = (file: string): Promise<string> =>
  new Promise((resolve, reject) => {
    const h = createHash("sha256");
    createReadStream(file).on("data", (d) => h.update(d)).on("end", () => resolve(h.digest("hex"))).on("error", reject);
  });

function gitState(root: string, id: string): RenderRecord["git"] {
  const git = (...args: string[]) => spawnSync("git", args, { cwd: root, encoding: "utf8" });
  const head = git("rev-parse", "HEAD");
  if (head.status !== 0) return null;
  const own = `${PROJECTS_DIR}/${id}`;
  const changed = git("status", "--porcelain", "--", ".", `:!${own}/renders.json`, `:!${own}/reviews.json`, `:!${own}/qa`);
  return { commit: head.stdout.trim(), dirty: changed.stdout.trim() !== "" };
}

const writeJson = (file: string, value: unknown) => writeFileSync(file, JSON.stringify(value, null, 2) + "\n");
const readRecords = <T>(file: string, parse: (v: unknown) => T): T => parse(existsSync(file) ? JSON.parse(readFileSync(file, "utf8")) : {});

/** Keeps the newest render of each quality and every render that a review refers to. */
export function keepRenders(renders: Renders, reviews: Reviews): Renders {
  const cited = new Set(reviews.reviews.map((r) => r.render));
  const newest = new Set((["preview", "production"] as const).map((q) => latestRender(renders, q)?.id));
  return { renders: renders.renders.filter((r) => newest.has(r.id) || cited.has(r.id)) };
}

/** Copies the readable part of a QA report next to the project; the full report stays in out/. */
function publishReport(report: QaReport, from: string, to: string) {
  rmSync(to, { recursive: true, force: true });
  mkdirSync(to, { recursive: true });
  copyFileSync(path.join(from, "qa-report.md"), path.join(to, "qa-report.md"));
  for (const image of Object.values(report.artifacts)) if (image) copyFileSync(path.join(from, image), path.join(to, path.basename(image)));
}

/**
 * Segments of a project's video, cut where a scene begins or ends. The key of each covers the scenes seen in
 * it, so a change inside one scene leaves the segments of the others alone.
 */
export function projectSegments(timeline: Pick<ProjectTimeline, "durationInFrames" | "scenes">, digests: PictureDigests): KeyedSegment[] {
  const ends = timeline.scenes.map((s) => s.from + s.durationInFrames);
  return planSegments([0, timeline.durationInFrames - 1], { boundaries: [...timeline.scenes.map((s) => s.from), ...ends] }).map((segment) => ({
    ...segment,
    key: [digests.common, ...timeline.scenes.filter((s, i) => s.from <= segment.to && ends[i]! > segment.from).map((s) => `${s.id}:${digests.scenes[s.id]}`)].join(" "),
  }));
}

export interface ProjectRenderOptions {
  log?: (line: string) => void;
  /** Folder that other machines see too: they and this one render the video together (docs/RENDERING.md). */
  shared?: string;
  /** Browsers side by side; default by cores and memory. */
  browsers?: number;
  /** Render every picture again. */
  fresh?: boolean;
}

/** Bundles the studio and renders the pictures that are not there yet. Without `output`, this machine only helps. */
async function renderPictures(studio: Studio, report: FullReport, quality: ProjectQuality, o: ProjectRenderOptions & { output?: string }) {
  const { root } = studio;
  const { data, timeline } = report;
  const dir = path.join(root, PROJECTS_DIR, data.id);
  const entry = ["index.ts", "index.tsx"].map((f) => path.join(dir, f)).find((f) => existsSync(f))!;
  const digests = () => pictureDigests(root, data.id, entry, timeline!.scenes.map((s) => s.id));
  syncAssets(root);
  const before = digests();
  (o.log ?? console.log)("Bundling…");
  const { serveUrl } = await bundleStudio();
  // The bundle is a copy. Pictures from it may only be kept under a key that describes that copy.
  if (JSON.stringify(digests()) !== JSON.stringify(before)) throw new Error("A file of the video changed while the studio was being bundled. Start the render again.");
  const segments = path.join("out", PROJECTS_DIR, data.id, `segments-${quality}`);
  if (o.fresh) rmSync(segments, { recursive: true, force: true });
  const pictures = await renderSegmented({
    serveUrl, job: { compositionId: mainCompositionId(data.id), quality }, segments: projectSegments(timeline!, before),
    dir: segments, output: o.output, shared: o.shared, browsers: o.browsers, log: o.log,
  });
  return { serveUrl, pictures };
}

const refuse = (report: FullReport, quality: ProjectQuality) => {
  const blockers = renderBlockers(report, quality);
  if (blockers.length) throw new Error(`Cannot render ${report.data.id} (${quality}):\n${blockers.map((b) => `  ${b}`).join("\n")}`);
};

/** Renders segments of a project into a shared folder, for a render that another machine finishes. */
export async function helpRender(studio: Studio, id: string, quality: ProjectQuality, o: ProjectRenderOptions & { shared: string }) {
  const report = reportProject(studio, id);
  refuse(report, quality);
  return (await renderPictures(studio, report, quality, o)).pictures;
}

export interface ProjectRenderResult {
  record: RenderRecord;
  qa: QaReport;
  summary: string;
}

export async function renderProject(studio: Studio, id: string, quality: ProjectQuality, options: ProjectRenderOptions = {}): Promise<ProjectRenderResult> {
  const log = options.log ?? console.log;
  const { root } = studio;
  const before = reportProject(studio, id);
  refuse(before, quality);
  const { data, timeline, selection, sound } = before;
  const project = data.project!;
  const storyboard = data.storyboard!;
  const dir = path.join(root, PROJECTS_DIR, id);
  const compositionId = mainCompositionId(id);
  // Taken before rendering: an edit made meanwhile must show up as "outdated".
  const { inputs, shared } = data.digests;
  const git = gitState(root, id);
  const createdAt = new Date().toISOString();
  const renderId = `${createdAt.slice(0, 19).replace(/[-:]/g, "").replace("T", "-")}-${quality}`;
  const outDir = path.join("out", PROJECTS_DIR, id);
  const output = path.join(outDir, `${id}-${quality}.mp4`);

  let audio: { file: string; lufs: number; voiceOnly: boolean } | undefined;
  if (sound?.audible) {
    log("Mixing the sound…");
    const mix = mixdown({ mix: sound.mix, narration: sound.narration, root: soundPath(root, id), identity: sound.identity, output: path.join(outDir, `${id}-${quality}.wav`), fps: project.fps, durationInFrames: timeline!.durationInFrames });
    for (const i of mix.issues) log(`  ${i.severity}: ${i.id}: ${i.message}`);
    audio = { file: mix.output, lufs: sound.mix.master?.targetLufs ?? sound.identity.master.targetLufs, voiceOnly: sound.mix.tracks.length === 0 };
  }
  const { serveUrl, pictures } = await renderPictures(studio, before, quality, { ...options, log, output });
  if (audio) muxAudio({ video: output, audio: audio.file, output });
  const probe = audio ? probeMedia(output, { countFrames: true }) : pictures.probe!;
  const seconds = timeline!.durationInFrames / project.fps;
  const wrong = audio ? validateOutput(probe, { fps: project.fps, frames: timeline!.durationInFrames, durationSec: seconds, requireAudio: true, maxAvDriftSec: 0.05 }) : [];
  if (wrong.length) throw new Error(`Render failed: ${wrong.map((i) => i.message).join(" ")}`);
  const { frames } = pictures;
  log(`Pictures: ${frames.rendered} rendered in ${(pictures.renderMs / 1000).toFixed(1)} s, ${frames.reused} kept from before.`);

  log("Technical QA…");
  const middle = timeline!.scenes.map((s) => s.from + Math.min(s.durationInFrames - 1, s.transitionFrames + Math.floor((s.durationInFrames - s.transitionFrames) / 2)));
  const layout = await collectLayoutBoxes({ serveUrl, compositionId, frames: middle });
  const primary = selection!.primary.manifest;
  const qaDir = path.join(outDir, `qa-${quality}`);
  const qa = await runQa({
    video: output,
    outDir: qaDir,
    context: { ...timelineQaContext(project, storyboard, timeline!, { scale: QUALITY_PRESETS[quality].scale, sound: audio }), styleId: primary.id, styleThresholds: primary.qa.thresholds },
    layout: { boxes: layout.boxes, canvas: layout.canvas, safeArea: projectSafeArea(project) },
    assetIssues: scanStaticAssets([dir], path.join(root, "public")).issues,
  });
  publishReport(qa, qaDir, path.join(dir, "qa", quality));

  const messages = (severity: string) => qa.checks.flatMap((c) => c.issues.filter((i) => i.severity === severity).map((i) => i.message));
  const video = probe.video!;
  const record: RenderRecord = {
    id: renderId,
    quality,
    composition: compositionId,
    createdAt,
    inputs,
    shared,
    git,
    engine: ENGINE_VERSION,
    styles: [selection!.primary, ...selection!.secondary].map((p) => p.key),
    narration: timeline!.narration,
    file: {
      path: output.split(path.sep).join("/"),
      sha256: await hashFile(output),
      bytes: probe.sizeBytes,
      width: video.width,
      height: video.height,
      fps: video.fps,
      frames: video.frames ?? 0,
      audio: probe.audio !== null,
    },
    renderSeconds: Math.round(pictures.renderMs / 100) / 10,
    reusedFrames: frames.reused,
    qa: { status: qa.status === "skipped" ? "fail" : qa.status, report: `qa/${quality}/qa-report.md`, errors: messages("error"), warnings: messages("warning") },
  };
  const file = path.join(dir, "renders.json");
  const renders = readRecords(file, (v) => RendersSchema.parse(v));
  const reviews = readRecords(path.join(dir, "reviews.json"), (v) => ReviewsSchema.parse(v));
  writeJson(file, keepRenders({ renders: [...renders.renders, record] }, reviews));
  return { record, qa, summary: `${qa.status.toUpperCase()}  ${record.file.path}  (${record.file.width}x${record.file.height}, ${record.file.frames} frames, ${record.renderSeconds} s${frames.reused ? `, ${frames.reused} frames kept` : ""})` };
}

export interface ApprovalInput {
  gate: Gate;
  by: string;
  /** The owner's words. */
  quote: string;
  link?: string;
  date: string;
}

/** Records an approval the owner gave, tied to the current content. */
export function recordApproval(studio: Studio, id: string, a: ApprovalInput): void {
  const report = reportProject(studio, id);
  const { data } = report;
  if (!data.project) throw new Error(`${id} has no valid project.json.`);
  if (data.project.purpose === "test") throw new Error(`${id} is a test project: it has no owner approvals.`);
  const errors = report.issues.filter((i) => i.level === "error");
  if (errors.length) throw new Error(`Fix the project first: ${errors[0]!.file}: ${errors[0]!.message}`);
  const step = report.steps.find((s) => s.id === (a.gate === "storyboard" ? "storyboard" : "revision"))!;
  if (step.state !== "waiting") throw new Error(`"${step.title}" is ${step.state} (${step.note}), so there is nothing to approve.`);
  const { story, inputs, shared } = data.digests;
  const file = path.join(studio.root, PROJECTS_DIR, id, "reviews.json");
  const reviews = readRecords(file, (v) => ReviewsSchema.parse(v));
  reviews.approvals.push({ gate: a.gate, by: a.by, date: a.date, quote: a.quote, ...(a.link ? { link: a.link } : {}), ...(a.gate === "storyboard" ? { digest: story } : { digest: inputs, shared }) });
  writeJson(file, ReviewsSchema.parse(reviews));
}
