/** Checks that need more than one file. Pure: node/load.ts reads the files. */
import { planAudio } from "../audio/plan";
import type { AudioMixConfig, Narration } from "../audio/schema";
import { checkResourcePlan, undecided, type ResourceCard, type ResourcePlan } from "../library";
import { StyleRegistryError, type ResolvedSelection, type StyleRegistry } from "../style-registry";
import { reviewTotal, type ArtisticReview, type Brief, type Gate, type RenderRecord, type Renders, type Reviews, type Script, type StepId, type Storyboard, type VideoProject, type WorkflowIssue, type WorkflowLevel } from "./schemas";
import { projectSound, selectedSound, type ProjectSound } from "./sound";
import { buildTimeline, type ProjectTimeline } from "./timeline";

export const PROJECT_FILES = {
  project: { file: "project.json", step: "style" },
  brief: { file: "brief.json", step: "brief" },
  script: { file: "script.json", step: "script" },
  storyboard: { file: "storyboard.json", step: "storyboard" },
  resources: { file: "resources.json", step: "missing" },
  narration: { file: "narration.json", step: "audio" },
  audio: { file: "audio.json", step: "audio" },
  reviews: { file: "reviews.json", step: "artistic-qa" },
  renders: { file: "renders.json", step: "preview" },
} as const satisfies Record<string, { file: string; step: StepId }>;

export interface ProjectData {
  /** Folder name. */
  id: string;
  project?: VideoProject;
  brief?: Brief;
  script?: Script;
  storyboard?: Storyboard;
  resources?: ResourcePlan;
  narration?: Narration;
  audio?: AudioMixConfig;
  reviews: Reviews;
  renders: Renders;
  /** Fingerprints of the files as they are now. */
  digests: { story: string; inputs: string; /** Engine, Style Pack and shared assets the project uses. */ shared: string };
  /** What only the disk knows. */
  disk: {
    registered: boolean;
    hasIndex: boolean;
    /** Outputs named in resources.json that do not exist. */
    missingOutputs: string[];
    /** Sound files the renderer can use: those inside an asset folder with metadata (see soundFile()). */
    hasAssetFile: (file: string) => boolean;
    /** Text of index.ts, to see which data files it passes on. */
    index: string;
    /** Issues found while reading: invalid JSON, schema errors, unfilled TODO texts. */
    issues: WorkflowIssue[];
  };
}

/** Used when no selected Style Pack sets qa.minimumScore (AGENTS.md, Visual QA). */
export const DEFAULT_MINIMUM_SCORE = 85;

export interface ProjectReport {
  data: ProjectData;
  selection?: ResolvedSelection;
  timeline?: ProjectTimeline;
  sound?: ProjectSound;
  minimumScore: number;
  issues: WorkflowIssue[];
}

/** The newest render of a quality. */
export const latestRender = (renders: Renders, quality: RenderRecord["quality"]): RenderRecord | undefined =>
  renders.renders.filter((r) => r.quality === quality).sort((a, b) => a.createdAt.localeCompare(b.createdAt)).at(-1);

/** Finished videos keep their record: the engine goes on changing, and the record names its commit. */
export const isClosed = (project?: Pick<VideoProject, "status">): boolean => project?.status === "delivered" || project?.status === "archived";

/** What changed after a render: the project itself, or the engine, style and shared assets under it. */
export function renderState(data: Pick<ProjectData, "project" | "digests">, r: Pick<RenderRecord, "inputs" | "shared">): "current" | "project-changed" | "shared-changed" {
  if (r.inputs !== data.digests.inputs) return "project-changed";
  return r.shared === data.digests.shared || isClosed(data.project) ? "current" : "shared-changed";
}

export type GateState = "not-needed" | "missing" | "outdated" | "approved";
/** Owner approval of a gate, compared with what the project contains now. */
export function gateState(data: ProjectData, gate: Gate): GateState {
  if (data.project?.purpose === "test") return "not-needed";
  const last = data.reviews.approvals.filter((a) => a.gate === gate).at(-1);
  if (!last) return "missing";
  return last.digest === (gate === "storyboard" ? data.digests.story : data.digests.inputs) ? "approved" : "outdated";
}

export const reviewPasses = (r: ArtisticReview, minimum: number, purpose: VideoProject["purpose"]): boolean =>
  !r.criticalFailures.length && (purpose === "test" || reviewTotal(r) >= minimum);

export function checkProject(data: ProjectData, library: { cards: readonly ResourceCard[]; registry: StyleRegistry }): ProjectReport {
  const issues: WorkflowIssue[] = [...data.disk.issues];
  const add = (level: WorkflowLevel, step: StepId, file: string, message: string) => issues.push({ level, step, file, message });
  const { project, brief, script, storyboard, resources } = data;
  // A finished video keeps its record even when the packs it used have moved on.
  const closed = isClosed(project);
  const live: WorkflowLevel = closed ? "warning" : "error";

  if (project && project.projectId !== data.id) add("error", "brief", "project.json", `projectId is "${project.projectId}", but the folder is "${data.id}".`);

  // Style ---------------------------------------------------------------------
  let selection: ResolvedSelection | undefined;
  if (project) {
    try {
      const resolved = library.registry.resolveSelection(project);
      selection = resolved;
      for (const i of resolved.issues) add(i.level === "error" ? live : "warning", "style", "project.json", i.message);
      if (project.purpose === "production") {
        for (const p of [resolved.primary, ...resolved.secondary]) {
          if (p.manifest.status !== "approved" && p.manifest.status !== "deprecated") add("warning", "style", "project.json", `Style ${p.key} is ${p.manifest.status}: the owner has not approved its look yet.`);
        }
      }
    } catch (error) {
      if (!(error instanceof StyleRegistryError)) throw error;
      add(live, "style", "project.json", error.message);
    }
  }
  const styles = project ? [project.primaryStyle, ...project.secondaryStyles.map((s) => s.id)] : [];

  // Script and storyboard -------------------------------------------------------
  if (script) {
    if (script.research.status === "open") add("todo", "research", "script.json", "Research is open.");
    for (const l of script.lines) if (l.kind === "fact" && !l.sources.length) add(script.research.status === "done" ? "error" : "todo", "research", "script.json", `Line "${l.id}" states a fact without a source.`);
    if (script.research.status === "not-needed" && script.lines.some((l) => l.kind === "fact")) add("error", "research", "script.json", "Research is marked not needed, but the script states facts.");
    const cited = new Set(script.lines.flatMap((l) => l.sources));
    for (const s of script.sources) if (!cited.has(s.id)) add("warning", "research", "script.json", `Source "${s.id}" is not used by any line.`);
  }
  let timeline: ProjectTimeline | undefined;
  if (project && script && storyboard) {
    timeline = buildTimeline({ project, script, storyboard, narration: data.narration?.lines });
    issues.push(...timeline.issues);
    for (const s of storyboard.scenes) if (s.style && !styles.includes(s.style)) add("error", "storyboard", "storyboard.json", `Scene "${s.id}" uses style "${s.style}", which project.json does not select.`);
    const known = new Set(script.lines.map((l) => l.id));
    for (const n of data.narration?.lines ?? []) if (!known.has(n.id)) add("error", "audio", "narration.json", `Line "${n.id}" is not in the script.`);
  }

  // Narration and sound -----------------------------------------------------------
  let sound: ProjectSound | undefined;
  if (project && timeline) {
    sound = projectSound(timeline, data.narration, data.audio, selection && selectedSound(library.registry, selection));
    for (const p of sound.problems) add("error", "audio", "audio.json", p);
    if (sound.audible && !sound.identityFrom && project.purpose === "production") add("warning", "audio", "project.json", `Style "${project.primaryStyle}" has no sound identity yet, so the neutral levels are used (docs/STYLE_PACK_SPEC.md, Sound identity).`);
    for (const f of ["narration", "audio"] as const) {
      if (data[f] && data.disk.hasIndex && !data.disk.index.includes(`./${f}.json`)) add("error", "audio", "index.ts", `does not pass ${f}.json to defineVideoProject().`);
    }
    for (const file of sound.files) if (!data.disk.hasAssetFile(file)) add("error", "audio", "assets", `${file.startsWith("@") ? file : `assets/${file}`} does not exist, or its folder has no metadata.json (docs/ASSETS.md).`);
    for (const i of planAudio(sound.mix, sound.narration, { fps: project.fps, durationInFrames: timeline.durationInFrames, identity: sound.identity }).issues) add(i.severity, "audio", "audio.json", `${i.id}: ${i.message}`);
    const voiced = (data.narration?.lines ?? []).filter((l) => l.file);
    const rough = voiced.filter((l) => l.timing === "silence-alignment" || (!l.words.length && l.timing !== "estimated"));
    if (rough.length) add("warning", "audio", "narration.json", `Word timings are a draft for ${rough.map((l) => l.id).join(", ")}: align them with the recording before delivery (core/audio/README.md).`);
    if (voiced.length && !data.narration?.voice) add("todo", "audio", "narration.json", "Say who speaks and under which terms the recording may be used (voice).");
    if (voiced.length && brief?.narration === "none") add("warning", "audio", "narration.json", "The brief asks for no voice, but lines are recorded.");
  }

  // Resources ---------------------------------------------------------------------
  if (resources) {
    for (const i of checkResourcePlan(resources, { cards: library.cards, project: data.id, styles })) add(i.level === "error" ? live : "warning", "missing", "resources.json", i.message);
    if (!resources.needs.length) add("todo", "missing", "resources.json", "No needs are listed yet.");
    for (const n of resources.needs) {
      if (n.decision === "open") add("todo", "missing", "resources.json", `Need "${n.id}" has no decision.`);
      for (const s of n.scenes) if (storyboard && !storyboard.scenes.some((x) => x.id === s)) add("error", "missing", "resources.json", `Need "${n.id}" names scene "${s}", which is not in the storyboard.`);
    }
    for (const n of undecided(resources)) add("todo", "delivery", "resources.json", `"${n.id}" was made for this video: decide whether it goes to the shared library (promotion) or stays here (declined).`);
  }
  for (const o of data.disk.missingOutputs) add("todo", "scenes", "resources.json", `${o} does not exist yet.`);
  if (data.disk.hasIndex && !data.disk.registered && project?.status !== "archived") add("error", "scenes", "index.ts", "The project is not registered in projects/index.ts.");

  // Renders and reviews ----------------------------------------------------------
  const minimumScore = Math.max(...(selection ? [selection.primary, ...selection.secondary].map((p) => p.manifest.qa.minimumScore ?? DEFAULT_MINIMUM_SCORE) : [DEFAULT_MINIMUM_SCORE]));
  const renderIds = new Set(data.renders.renders.map((r) => r.id));
  for (const r of data.reviews.reviews) {
    if (!renderIds.has(r.render)) add("error", "artistic-qa", "reviews.json", `Review "${r.id}" is about render "${r.render}", which is not in renders.json.`);
    for (const i of r.issues) if (i.scene && storyboard && !storyboard.scenes.some((s) => s.id === i.scene) && i.status === "open") add("error", "revision", "reviews.json", `Issue "${i.id}" names scene "${i.scene}", which is not in the storyboard.`);
  }
  for (const gate of ["storyboard", "preview"] as const) {
    if (gateState(data, gate) === "outdated") add("warning", gate === "storyboard" ? "storyboard" : "revision", "reviews.json", `The project changed after the owner approved the ${gate}. Show the change and ask again.`);
  }
  const seen = data.reviews.approvals.filter((a) => a.gate === "preview").at(-1);
  if (seen?.shared && seen.shared !== data.digests.shared && !closed && gateState(data, "preview") === "approved") {
    add("warning", "revision", "reviews.json", "The engine or the style changed after the owner approved the preview. Compare a new preview with the approved one, and ask again if it looks different.");
  }
  return { data, selection, timeline, sound, minimumScore, issues };
}
