/**
 * Node-only Style Pack discovery. Do not import from code that runs inside the Remotion bundle.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { RESOURCE_CATEGORIES, StylePackManifestSchema, type StylePackManifest } from "../manifest-schema";
import { StyleRegistry, type StyleRegistryOptions } from "../registry";
import type { StyleIssue } from "../types";

export const MANIFEST_FILE = "style.json";

export interface DiscoveredPack {
  /** Absolute pack directory. */
  dir: string;
  manifestPath: string;
  /** Raw JSON (undefined when the file could not be parsed). */
  raw: unknown;
  manifest?: StylePackManifest;
  issues: StyleIssue[];
}

/**
 * Finds Style Packs: every direct sub-directory of `stylesDir` that contains a style.json.
 * Directories whose name starts with "_" or "." are skipped (templates, scratch).
 */
export function discoverStylePacks(stylesDir: string): DiscoveredPack[] {
  if (!existsSync(stylesDir)) return [];
  const out: DiscoveredPack[] = [];
  for (const name of readdirSync(stylesDir).sort()) {
    if (name.startsWith("_") || name.startsWith(".")) continue;
    const dir = path.join(stylesDir, name);
    if (!statSync(dir).isDirectory()) continue;
    const manifestPath = path.join(dir, MANIFEST_FILE);
    if (!existsSync(manifestPath)) continue;
    out.push(inspectPack(dir));
  }
  return out;
}

/** Parses and validates one pack directory, including the files its manifest points to. */
export function inspectPack(dir: string): DiscoveredPack {
  const manifestPath = path.join(dir, MANIFEST_FILE);
  const label = path.basename(dir);
  let raw: unknown;
  try {
    raw = JSON.parse(readFileSync(manifestPath, "utf8"));
  } catch (err) {
    return {
      dir,
      manifestPath,
      raw: undefined,
      issues: [
        {
          level: "error",
          code: "MANIFEST_INVALID",
          pack: label,
          message: `${label}: ${MANIFEST_FILE} is not valid JSON (${(err as Error).message}).`,
        },
      ],
    };
  }
  const parsed = StylePackManifestSchema.safeParse(raw);
  if (!parsed.success) {
    return {
      dir,
      manifestPath,
      raw,
      issues: parsed.error.issues.map((i) => ({
        level: "error" as const,
        code: "MANIFEST_INVALID" as const,
        pack: label,
        path: i.path.map(String).join("."),
        message: `${label}: ${i.path.map(String).join(".") || "(root)"}: ${i.message}`,
      })),
    };
  }
  const manifest = parsed.data;
  return { dir, manifestPath, raw, manifest, issues: checkPackFiles(dir, manifest) };
}

/** Every path a manifest references must exist inside the pack; the directory must match the id. */
export function checkPackFiles(dir: string, manifest: StylePackManifest): StyleIssue[] {
  const key = `${manifest.id}@${manifest.version}`;
  const issues: StyleIssue[] = [];
  if (path.basename(dir) !== manifest.id) {
    issues.push({
      level: "warning",
      code: "DIRECTORY_MISMATCH",
      pack: key,
      message: `${key} lives in "${path.basename(dir)}/"; expected "styles/${manifest.id}/".`,
    });
  }
  const refs: { p: string; where: string }[] = [];
  if (manifest.tokens) refs.push({ p: manifest.tokens, where: "tokens" });
  if (manifest.changelog) refs.push({ p: manifest.changelog, where: "changelog" });
  if (manifest.qa.visualQa) refs.push({ p: manifest.qa.visualQa, where: "qa.visualQa" });
  for (const [k, p] of Object.entries(manifest.docs)) refs.push({ p, where: `docs.${k}` });
  for (const [k, p] of Object.entries(manifest.sound?.cues ?? {})) refs.push({ p: `assets/${p}`, where: `sound.cues.${k}` });
  for (const c of RESOURCE_CATEGORIES) {
    manifest.provides[c].forEach((e, i) => {
      if (e.file) refs.push({ p: e.file, where: `provides.${c}[${i}].file` });
    });
  }
  for (const r of refs) {
    if (!existsSync(path.join(dir, r.p))) {
      issues.push({
        level: "error",
        code: "FILE_MISSING",
        pack: key,
        path: r.where,
        message: `${key}: ${r.where} points to "${r.p}", which does not exist.`,
      });
    }
  }
  return issues;
}

/**
 * Discovers packs on disk and registers the valid ones (manifest only) in a new registry,
 * so graph and compatibility checks can run without loading any React code.
 */
export function registryFromDisk(stylesDir: string, options?: StyleRegistryOptions) {
  const discovered = discoverStylePacks(stylesDir);
  const registry = new StyleRegistry(options);
  for (const d of discovered) {
    if (!d.manifest) continue;
    const res = registry.register({ manifest: d.raw, root: d.dir }, { manifestOnly: true });
    d.issues.push(...res.issues);
  }
  return { registry, discovered };
}
