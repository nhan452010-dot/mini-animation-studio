/** Node-only: starts a video project from projects/_template/. */
import { cpSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { FORMATS, type FormatId } from "../../render/formats";
import type { StyleRegistry } from "../../style-registry";
import { projectId, VideoProjectSchema, type VideoProjectInput } from "../schemas";
import { PROJECTS_DIR } from "./load";

export interface CreateProjectOptions {
  id: string;
  style: string;
  durationSeconds: number;
  title?: string;
  format?: FormatId;
  fps?: number;
  language?: string;
}

/** Adds the project to the text of projects/index.ts: one import and one entry in the list. */
export function registerProject(source: string, id: string): string {
  const camel = id.replace(/-([a-z0-9])/g, (_, c: string) => c.toUpperCase());
  const name = /^\d/.test(camel) ? `project${camel}` : camel;
  const imports = [...source.matchAll(/^import .*;$/gm)];
  const last = imports.at(-1);
  const list = /(installedProjects: InstalledVideoProject\[\] = \[)([^\]]*)(\])/;
  if (!last || !list.test(source)) throw new Error(`Cannot add ${id} to projects/index.ts: add its import and list entry by hand.`);
  const at = last.index + last[0].length;
  return `${source.slice(0, at)}\nimport ${name} from "./${id}";${source.slice(at)}`.replace(list, (_, open: string, entries: string, close: string) => `${open}${entries.trim() ? `${entries.trimEnd().replace(/,$/, "")}, ` : ""}${name}${close}`);
}

/** Copies the template, fills project.json with the style locked to its installed version, and registers the project. */
export function createProject(root: string, registry: StyleRegistry, o: CreateProjectOptions): string {
  const id = projectId.parse(o.id);
  const dir = path.join(root, PROJECTS_DIR, id);
  if (existsSync(dir)) throw new Error(`projects/${id} already exists.`);
  const pack = registry.resolve(o.style);
  const format = FORMATS[o.format ?? "vertical-9x16"];
  if (!format) throw new Error(`Unknown format "${o.format}". Use one of ${Object.keys(FORMATS).join(", ")}.`);
  const config: VideoProjectInput = {
    specVersion: 1,
    projectId: id,
    title: o.title ?? id,
    primaryStyle: pack.manifest.id,
    styleVersion: pack.manifest.version,
    secondaryStyles: [],
    language: o.language ?? "vi",
    durationSeconds: o.durationSeconds,
    width: format.width,
    height: format.height,
    fps: o.fps ?? format.fps,
  };
  VideoProjectSchema.parse(config);
  const listFile = path.join(root, PROJECTS_DIR, "index.ts");
  const list = registerProject(readFileSync(listFile, "utf8"), id);
  cpSync(path.join(root, PROJECTS_DIR, "_template"), dir, { recursive: true, filter: (f) => path.basename(f) !== "README.md" });
  writeFileSync(path.join(dir, "project.json"), JSON.stringify(config, null, 2) + "\n");
  const narration = path.join(dir, "narration.json");
  writeFileSync(narration, JSON.stringify({ ...(JSON.parse(readFileSync(narration, "utf8")) as object), language: config.language }, null, 2) + "\n");
  const index = path.join(dir, "index.ts");
  writeFileSync(index, readFileSync(index, "utf8").replaceAll("__PROJECT_ID__", id));
  writeFileSync(listFile, list);
  return dir;
}
