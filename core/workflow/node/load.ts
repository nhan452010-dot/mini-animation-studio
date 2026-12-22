/** Node-only: reads a video project from projects/<id>/. */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import type { z } from "zod";
import { AudioMixSchema, NarrationSchema } from "../../audio/schema";
import { ResourcePlanSchema } from "../../library/plan";
import { loadLibrary, type Library } from "../../library/node/load";
import { StyleRegistry } from "../../style-registry";
import { healthyFixtures } from "../../style-registry/__fixtures__/packs";
import { checkProject, PROJECT_FILES, type ProjectData, type ProjectReport } from "../check";
import { BriefSchema, RendersSchema, ReviewsSchema, ScriptSchema, StoryboardSchema, VideoProjectSchema, type StepId, type WorkflowIssue } from "../schemas";
import { blockersFor, projectSteps, type StepStatus } from "../steps";
import { projectDigests, sharedDigest } from "./fingerprint";

export const PROJECTS_DIR = "projects";
/** Text left by the template. Such a file counts as unfinished, not as wrong. */
const PLACEHOLDER = /^TODO\b/;

export const listProjects = (root: string): string[] => {
  const dir = path.join(root, PROJECTS_DIR);
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory() && !/^[._]/.test(d.name)).map((d) => d.name).sort();
};

function placeholders(value: unknown, at = ""): string[] {
  if (typeof value === "string") return PLACEHOLDER.test(value) ? [at] : [];
  if (Array.isArray(value)) return value.flatMap((v, i) => placeholders(v, `${at}[${i}]`));
  if (value && typeof value === "object") return Object.entries(value).flatMap(([k, v]) => placeholders(v, at ? `${at}.${k}` : k));
  return [];
}

export function loadProject(root: string, id: string): ProjectData {
  const dir = path.join(root, PROJECTS_DIR, id);
  const issues: WorkflowIssue[] = [];
  const load = <S extends z.ZodType>({ file, step }: { file: string; step: StepId }, schema: S): z.output<S> | undefined => {
    const full = path.join(dir, file);
    if (!existsSync(full)) return undefined;
    let json: unknown;
    try {
      json = JSON.parse(readFileSync(full, "utf8"));
    } catch (error) {
      issues.push({ level: "error", step, file, message: `is not valid JSON (${(error as Error).message}).` });
      return undefined;
    }
    const open = placeholders(json);
    if (open.length) {
      issues.push({ level: "todo", step, file, message: `still has template text at ${open.slice(0, 4).join(", ")}${open.length > 4 ? ` and ${open.length - 4} more` : ""}.` });
    }
    const result = schema.safeParse(json);
    if (!result.success) {
      issues.push(...result.error.issues.map((i): WorkflowIssue => ({ level: "error", step, file, message: `${i.path.map(String).join(".") || "(root)"}: ${i.message}.` })));
      return undefined;
    }
    return result.data;
  };

  const project = load(PROJECT_FILES.project, VideoProjectSchema);
  if (!project && !issues.length) issues.push({ level: "error", step: "style", file: "project.json", message: "is missing." });
  const resources = load(PROJECT_FILES.resources, ResourcePlanSchema);
  const index = path.join(root, PROJECTS_DIR, "index.ts");
  const own = ["index.ts", "index.tsx"].map((f) => path.join(dir, f)).find((f) => existsSync(f));
  return {
    id,
    project,
    brief: load(PROJECT_FILES.brief, BriefSchema),
    script: load(PROJECT_FILES.script, ScriptSchema),
    storyboard: load(PROJECT_FILES.storyboard, StoryboardSchema),
    resources,
    narration: load(PROJECT_FILES.narration, NarrationSchema),
    audio: load(PROJECT_FILES.audio, AudioMixSchema),
    reviews: load(PROJECT_FILES.reviews, ReviewsSchema) ?? { approvals: [], reviews: [] },
    renders: load(PROJECT_FILES.renders, RendersSchema) ?? { renders: [] },
    digests: { ...projectDigests(dir), shared: own ? sharedDigest(root, own, (resources?.needs ?? []).flatMap((n) => n.ref ?? [])) : "" },
    disk: {
      registered: existsSync(index) && new RegExp(`^import .* from ["']\\./${id}(?:/index)?["']`, "m").test(readFileSync(index, "utf8")),
      hasIndex: own !== undefined,
      index: own ? readFileSync(own, "utf8") : "",
      hasAssetFile: (file) => existsSync(path.join(dir, "assets", file)) && existsSync(path.join(dir, "assets", file.split("/")[0]!, "metadata.json")),
      missingOutputs: (resources?.needs ?? []).flatMap((n) => (n.output && !existsSync(path.join(dir, n.output)) ? [n.output] : [])),
      issues,
    },
  };
}

export interface Studio {
  root: string;
  library: Library;
  /** Test projects use the registry's neutral fixtures instead of the installed Style Packs. */
  fixtures: Library;
}

export function loadStudio(root: string): Studio {
  return { root, library: loadLibrary(root), fixtures: loadLibrary(root, StyleRegistry.from(healthyFixtures)) };
}

export interface FullReport extends ProjectReport {
  steps: StepStatus[];
}

export function reportProject(studio: Studio, id: string): FullReport {
  const data = loadProject(studio.root, id);
  const report = checkProject(data, data.project?.purpose === "test" ? studio.fixtures : studio.library);
  const steps = projectSteps(report);
  if (data.project?.status === "delivered") {
    for (const s of blockersFor(steps, "delivery")) {
      report.issues.push({ level: "error", step: s.id, file: "project.json", message: `The project is marked delivered, but "${s.title}" is not finished (${s.note}).` });
    }
  }
  return { ...report, steps };
}
