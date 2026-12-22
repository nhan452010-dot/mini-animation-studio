/** Node-only: fingerprints that tell whether something changed after a render or an approval. */
import { createHash } from "node:crypto";
import { existsSync, lstatSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";

const sha = (parts: Iterable<string | Buffer>): string => {
  const h = createHash("sha256");
  for (const p of parts) h.update(p).update("\0");
  return h.digest("hex").slice(0, 16);
};

const TEXT_FILE = /\.(?:json|tsx?|css|glsl|vert|frag|svg|md|txt|srt|vtt|csv)$/;
/** Git may check text out with Windows line endings; that is not a change. */
const contents = (file: string): string | Buffer => (TEXT_FILE.test(file) ? readFileSync(file, "utf8").replace(/\r\n/g, "\n") : readFileSync(file));

/** Files the operating system leaves behind. */
const isLitter = (file: string) => /(?:^|\/)(?:\.[^/]*|Thumbs\.db|desktop\.ini)$/.test(file);
const filesIn = (dir: string): string[] =>
  readdirSync(dir, { recursive: true, withFileTypes: true })
    .filter((e) => e.isFile())
    .map((e) => path.relative(dir, path.join(e.parentPath, e.name)).split(path.sep).join("/"))
    .filter((f) => !isLitter(f))
    .sort();

/** Records about the project rather than parts of the video: they do not change its fingerprint. */
const isRecord = (file: string) => ["reviews.json", "renders.json", "README.md"].includes(file) || file.startsWith("qa/") || /\.test\.tsx?$/.test(file);

/** project.json without the fields that only track progress. */
const videoSettings = (json: string): string => {
  try {
    const { status: _status, delivery: _delivery, title: _title, ...rest } = JSON.parse(json) as Record<string, unknown>;
    return JSON.stringify(rest);
  } catch {
    return json;
  }
};

/** What the owner approves in the storyboard (story), and everything in the project's folder that makes the video (inputs). */
export function projectDigests(dir: string): { story: string; inputs: string } {
  const at = (f: string) => path.join(dir, f);
  return {
    story: sha(["brief.json", "script.json", "storyboard.json"].map((f) => (existsSync(at(f)) ? contents(at(f)) : ""))),
    inputs: sha(filesIn(dir).filter((f) => !isRecord(f)).flatMap((f) => [f, f === "project.json" ? videoSettings(readFileSync(at(f), "utf8")) : contents(at(f))])),
  };
}

const CANDIDATES = ["", ".ts", ".tsx", ".json", "/index.ts", "/index.tsx"];
const isFile = (file: string) => lstatSync(file, { throwIfNoEntry: false })?.isFile() ?? false;
const SPECIFIER = /(?:\bfrom\s*|\bimport\s*\(?\s*)["'](\.{1,2}\/[^"']+)["']/g;

/** Every file that code reaches through relative imports. */
function importedFiles(entry: string): Set<string> {
  const seen = new Set<string>();
  const queue = [entry];
  for (let file = queue.pop(); file; file = queue.pop()) {
    if (seen.has(file)) continue;
    seen.add(file);
    if (!/\.tsx?$/.test(file)) continue;
    for (const [, specifier] of readFileSync(file, "utf8").matchAll(SPECIFIER)) {
      const base = path.resolve(path.dirname(file), specifier!);
      const found = CANDIDATES.map((c) => base + c).find(isFile);
      if (found) queue.push(found);
    }
  }
  return seen;
}

/** Folder of a library ref to an asset outside the project. */
const assetFolder = (ref: string): string | undefined => {
  const [, shared, pack, styleAsset] = /^asset:(?:shared\/([^/]+)|style\/([^/]+)\/([^/]+))$/.exec(ref) ?? [];
  return shared ? `assets/shared/${shared}` : pack ? `styles/${pack}/assets/${styleAsset}` : undefined;
};

/**
 * Everything outside the project's folder that its picture depends on: engine and Style Pack code it
 * imports, directly or not, the assets its resource plan names, and the versions of the packages.
 * Imports through an index file count as a whole, so this may report a change that is not visible.
 */
export function sharedDigest(root: string, entry: string, refs: readonly string[]): string {
  const own = path.dirname(entry) + path.sep;
  const code = [...importedFiles(entry)].filter((f) => !f.startsWith(own));
  const assets = refs.flatMap((ref) => {
    const dir = path.join(root, assetFolder(ref) ?? "\0");
    return assetFolder(ref) && existsSync(dir) ? filesIn(dir).map((f) => path.join(dir, f)) : [];
  });
  const packages = path.join(root, "package.json");
  const dependencies = existsSync(packages) ? JSON.stringify((JSON.parse(readFileSync(packages, "utf8")) as { dependencies?: unknown }).dependencies ?? {}) : "";
  const files = [...new Set([...code, ...assets])].map((f) => ({ name: path.relative(root, f).split(path.sep).join("/"), f })).sort((a, b) => (a.name < b.name ? -1 : 1));
  return sha([dependencies, ...files.flatMap(({ name, f }) => [name, contents(f)])]);
}
