/**
 * Where a project stands in the sixteen steps. The state is derived from the files, never typed in by
 * hand, so it cannot claim more than what exists. Only the owner's approvals are recorded facts.
 */
import { ASSET_TYPES } from "../assets/metadata";
import { undecided } from "../library";
import { gateState, latestRender, renderState, reviewPasses, type ProjectReport } from "./check";
import { reviewTotal, STEPS, type Gate, type RenderRecord, type StepId } from "./schemas";

/**
 * done · open (work to do) · problem (an error to fix) · outdated (done, but the project changed
 * afterwards) · waiting (the owner decides) · not-needed
 */
export type StepState = "done" | "open" | "problem" | "outdated" | "waiting" | "not-needed";
export interface StepStatus {
  id: StepId;
  title: string;
  state: StepState;
  note: string;
}

const isAssetNeed = (category: string) => category === "assets" || (ASSET_TYPES as readonly string[]).includes(category);
const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function projectSteps(report: ProjectReport): StepStatus[] {
  const { data, timeline, selection, minimumScore } = report;
  const { project, brief, script, storyboard, resources } = data;
  const needs = resources?.needs ?? [];
  const purpose = project?.purpose ?? "production";

  type Result = [StepState, string];
  const gate = (g: Gate, ready: string): Result => {
    const state = gateState(data, g);
    if (state === "approved" || state === "not-needed") return ["done", ready];
    return state === "outdated" ? ["waiting", `${ready}; changed since the owner approved it, ask again`] : ["waiting", `${ready}; needs the owner's approval`];
  };
  const searched = (list: typeof needs, what: string): Result => {
    if (!resources?.needs.length) return ["open", "list the needs in resources.json"];
    if (!list.length) return ["not-needed", `no ${what} needed`];
    const open = list.filter((n) => !n.searched.length && n.decision !== "drop");
    return open.length ? ["open", `not searched yet: ${open.map((n) => n.id).join(", ")}`] : ["done", count(list.length, "need")];
  };
  const render = (r: RenderRecord | undefined): Result => {
    if (!r) return ["open", "not rendered"];
    const state = renderState(data, r);
    if (state === "project-changed") return ["outdated", `${r.id} shows an older version of the project`];
    if (state === "shared-changed") return ["outdated", `the engine, style or a shared asset changed after ${r.id}: render again and compare`];
    return ["done", `${r.id}, ${r.file.width}x${r.file.height}, ${r.file.frames} frames`];
  };
  const preview = latestRender(data.renders, "preview");
  const production = latestRender(data.renders, "production");
  const qa = (r: RenderRecord | undefined): Result => {
    if (!r) return ["open", "needs a render"];
    if (renderState(data, r) !== "current") return ["outdated", `ran on ${r.id}`];
    if (r.qa.status === "fail") return ["problem", r.qa.errors[0] ?? "failed"];
    return ["done", r.qa.warnings.length ? `passed, ${count(r.qa.warnings.length, "warning")} to look at` : "passed"];
  };
  const review = data.reviews.reviews.filter((r) => r.render === preview?.id).at(-1);
  const openIssues = data.reviews.reviews.flatMap((r) => r.issues.filter((i) => i.status === "open"));

  const result: Record<StepId, () => Result> = {
    brief: () => (brief ? ["done", brief.topic] : ["open", "write brief.json"]),
    research: () => {
      if (!script) return ["open", "write script.json"];
      if (script.research.status === "not-needed") return ["not-needed", script.research.notes ?? ""];
      return script.research.status === "done" ? ["done", count(script.sources.length, "source")] : ["open", "find and check sources"];
    },
    script: () => (script ? ["done", count(script.lines.length, "line")] : ["open", "write script.json"]),
    storyboard: () => {
      if (!storyboard || !timeline || !script || !brief) return ["open", storyboard ? "needs brief and script" : "write storyboard.json"];
      return gate("storyboard", `${count(storyboard.scenes.length, "scene")}, ${(timeline.durationInFrames / timeline.fps).toFixed(1)} s`);
    },
    style: () => (selection ? ["done", [selection.primary, ...selection.secondary].map((p) => `${p.key} (${p.manifest.status})`).join(", ")] : ["open", "choose a style in project.json"]),
    assets: () => searched(needs.filter((n) => isAssetNeed(n.category)), "assets"),
    components: () => searched(needs.filter((n) => !isAssetNeed(n.category)), "components"),
    missing: () => {
      if (!needs.length) return ["open", "list the needs in resources.json"];
      const open = needs.filter((n) => n.decision === "open");
      if (open.length) return ["open", `no decision: ${open.map((n) => n.id).join(", ")}`];
      const n = (d: string) => needs.filter((x) => x.decision === d).length;
      return ["done", `${n("reuse")} reused, ${n("adapt")} adapted, ${n("create")} new`];
    },
    scenes: () => {
      if (!data.disk.hasIndex) return ["open", "write index.ts and the scene components"];
      return data.disk.missingOutputs.length ? ["open", `missing: ${data.disk.missingOutputs.join(", ")}`] : ["done", "registered"];
    },
    audio: () => {
      if (!brief || !timeline) return ["open", "needs brief and storyboard"];
      if (brief.narration === "none" && brief.music === "none") return ["not-needed", "no voice and no music in the brief"];
      const lines = data.narration?.lines ?? [];
      const silent = timeline.lines.filter((l) => l.estimated || !lines.find((n) => n.id === l.id)?.file);
      if (brief.narration === "voice" && silent.length) return ["open", `not recorded: ${silent.map((l) => l.id).join(", ")}`];
      if (brief.music === "yes" && !data.audio?.tracks.some((t) => t.kind === "music")) return ["open", "add the music to audio.json"];
      return ["done", [brief.narration === "voice" ? `${count(timeline.lines.length, "line")} recorded` : "", brief.music === "yes" ? "music" : ""].filter(Boolean).join(", ")];
    },
    preview: () => render(preview),
    "technical-qa": () => qa(preview),
    "artistic-qa": () => {
      if (!preview) return ["open", "needs a preview"];
      if (renderState(data, preview) !== "current") return ["outdated", "the review was made on an older preview"];
      if (!review) return ["open", `watch ${preview.id} and score it in reviews.json`];
      const score = `${reviewTotal(review)}/100${purpose === "test" ? "" : `, needs ${minimumScore}`}`;
      if (review.criticalFailures.length) return ["problem", `rejected: ${review.criticalFailures[0]}`];
      return reviewPasses(review, minimumScore, purpose) ? ["done", score] : ["problem", score];
    },
    revision: () => {
      if (!review) return ["open", "needs an artistic review"];
      if (openIssues.length) return ["open", `open: ${openIssues.map((i) => i.id).join(", ")}`];
      return gate("preview", "no open issues");
    },
    production: () => {
      const [state, note] = render(production);
      if (state !== "done") return [state, note];
      const [qaState, qaNote] = qa(production);
      return [qaState, `${note}; technical QA ${qaNote}`];
    },
    delivery: () => {
      const left = undecided(resources ?? { needs: [] });
      if (left.length) return ["open", `promotion not decided: ${left.map((n) => n.id).join(", ")}`];
      return project?.status === "delivered" && project.delivery ? ["done", `${project.delivery.date}, ${project.delivery.location}`] : ["open", "hand the file over, then set status and delivery in project.json"];
    },
  };

  return STEPS.map(({ id, title }) => {
    const own = report.issues.filter((i) => i.step === id);
    const error = own.find((i) => i.level === "error");
    if (error) return { id, title, state: "problem", note: `${error.file}: ${error.message}` };
    const [state, note] = result[id]();
    const todo = own.find((i) => i.level === "todo");
    if (todo && (state === "done" || state === "waiting")) return { id, title, state: "open", note: `${todo.file}: ${todo.message}` };
    return { id, title, state, note };
  });
}

const FINISHED: ReadonlySet<StepState> = new Set(["done", "not-needed"]);
export const isFinished = (s: StepStatus): boolean => FINISHED.has(s.state);

/** Steps that must be finished before the expensive production render. */
export const blockersFor = (steps: readonly StepStatus[], target: StepId): StepStatus[] =>
  steps.slice(0, STEPS.findIndex((s) => s.id === target)).filter((s) => !isFinished(s));

/** First unfinished step: what to do now. */
export const nextStep = (steps: readonly StepStatus[]): StepStatus | undefined => steps.find((s) => !isFinished(s));
