/** Node-only: renders a project's video, runs technical QA with what the storyboard says, and records both. */
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFileSync, createReadStream, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { mixdown } from "../../audio/node/mixdown";
import { NEUTRAL_SOUND } from "../../audio/schema";
import { scanStaticAssets } from "../../qa/node/assets";
import { collectLayoutBoxes } from "../../qa/node/layout";
import { runQa, type QaReport } from "../../qa/node/run-qa";
import { bundleStudio, runRender, summarizeRenderLog } from "../../render/node/render";
import { QUALITY_PRESETS } from "../../render/presets";
import { ENGINE_VERSION } from "../../version";
import { latestRender } from "../check";
import { mainCompositionId } from "../define";
import { RendersSchema, ReviewsSchema, type Gate, type RenderRecord, type Renders, type Reviews } from "../schemas";
import { blockersFor, type StepStatus } from "../steps";
import { projectSafeArea, timelineQaContext } from "../timeline";
import { PROJECTS_DIR, projectDigests, reportProject, type FullReport, type Studio } from "./load";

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

export interface ProjectRenderResult {
  record: RenderRecord;
  qa: QaReport;
  summary: string;
}

export async function renderProject(studio: Studio, id: string, quality: ProjectQuality, log: (line: string) => void = console.log): Promise<ProjectRenderResult> {
  const { root } = studio;
  const before = reportProject(studio, id);
  const blockers = renderBlockers(before, quality);
  if (blockers.length) throw new Error(`Cannot render ${id} (${quality}):\n${blockers.map((b) => `  ${b}`).join("\n")}`);
  const { data, timeline, selection, sound } = before;
  const project = data.project!;
  const storyboard = data.storyboard!;
  const dir = path.join(root, PROJECTS_DIR, id);
  const compositionId = mainCompositionId(id);
  // Taken before rendering: an edit made meanwhile must show up as "outdated".
  const inputs = data.digests.inputs;
  const git = gitState(root, id);
  const createdAt = new Date().toISOString();
  const renderId = `${createdAt.slice(0, 19).replace(/[-:]/g, "").replace("T", "-")}-${quality}`;
  const outDir = path.join("out", PROJECTS_DIR, id);
  const output = path.join(outDir, `${id}-${quality}.mp4`);

  let audio: { file: string; lufs: number; voiceOnly: boolean } | undefined;
  if (sound?.audible) {
    log("Mixing the sound…");
    const mix = mixdown({ mix: sound.mix, narration: sound.narration, root: path.join(dir, "assets"), output: path.join(outDir, `${id}-${quality}.wav`), fps: project.fps, durationInFrames: timeline!.durationInFrames });
    for (const i of mix.issues) log(`  ${i.severity}: ${i.id}: ${i.message}`);
    audio = { file: mix.output, lufs: sound.mix.master?.targetLufs ?? NEUTRAL_SOUND.master.targetLufs, voiceOnly: sound.mix.tracks.length === 0 };
  }
  log("Bundling…");
  const { serveUrl } = await bundleStudio();
  const render = await runRender({ serveUrl, job: { compositionId, quality, output, ...(audio ? { audio: { file: audio.file } } : {}) } });
  log(summarizeRenderLog(render));
  if (render.status !== "ok") throw new Error(`Render failed: ${render.error?.message ?? "unknown error"}`);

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
  const video = render.output!.probe!.video!;
  const record: RenderRecord = {
    id: renderId,
    quality,
    composition: compositionId,
    createdAt,
    inputs,
    git,
    engine: ENGINE_VERSION,
    styles: [selection!.primary, ...selection!.secondary].map((p) => p.key),
    narration: timeline!.narration,
    file: {
      path: output.split(path.sep).join("/"),
      sha256: await hashFile(output),
      bytes: render.output!.sizeBytes,
      width: video.width,
      height: video.height,
      fps: video.fps,
      frames: video.frames ?? 0,
      audio: render.output!.probe!.audio !== null,
    },
    renderSeconds: Math.round((render.timings.renderMs ?? 0) / 100) / 10,
    qa: { status: qa.status === "skipped" ? "fail" : qa.status, report: `qa/${quality}/qa-report.md`, errors: messages("error"), warnings: messages("warning") },
  };
  const file = path.join(dir, "renders.json");
  const renders = readRecords(file, (v) => RendersSchema.parse(v));
  const reviews = readRecords(path.join(dir, "reviews.json"), (v) => ReviewsSchema.parse(v));
  writeJson(file, keepRenders({ renders: [...renders.renders, record] }, reviews));
  return { record, qa, summary: `${qa.status.toUpperCase()}  ${record.file.path}  (${record.file.width}x${record.file.height}, ${record.file.frames} frames, ${record.renderSeconds} s)` };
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
  const digests = projectDigests(path.join(studio.root, PROJECTS_DIR, id));
  const file = path.join(studio.root, PROJECTS_DIR, id, "reviews.json");
  const reviews = readRecords(file, (v) => ReviewsSchema.parse(v));
  reviews.approvals.push({ gate: a.gate, by: a.by, date: a.date, quote: a.quote, ...(a.link ? { link: a.link } : {}), digest: a.gate === "storyboard" ? digests.story : digests.inputs });
  writeJson(file, ReviewsSchema.parse(reviews));
}
