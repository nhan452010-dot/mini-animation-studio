/** Node-only: fingerprints that tell whether something changed after a render or an approval. */
import { createHash } from "node:crypto";
import { closeSync, existsSync, lstatSync, openSync, readdirSync, readFileSync, readSync, statSync } from "node:fs";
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

const resolveImport = (from: string, specifier: string): string | undefined => {
  const base = path.resolve(path.dirname(from), specifier);
  return CANDIDATES.map((c) => base + c).find(isFile);
};

/** Every file that code reaches through relative imports, the entries included. */
function importedFiles(...entries: string[]): Set<string> {
  const seen = new Set<string>();
  const queue = [...entries];
  for (let file = queue.pop(); file; file = queue.pop()) {
    if (seen.has(file)) continue;
    seen.add(file);
    if (!/\.tsx?$/.test(file)) continue;
    for (const [, specifier] of readFileSync(file, "utf8").matchAll(SPECIFIER)) {
      const found = resolveImport(file, specifier!);
      if (found) queue.push(found);
    }
  }
  return seen;
}

/**
 * The module of each scene component, read from `scenes: { … }` in index.ts. undefined when it is written in a
 * way this does not understand; everything then counts as shared by all scenes.
 */
export function sceneModules(entry: string, sceneIds: readonly string[]): Record<string, string> | undefined {
  const code = readFileSync(entry, "utf8").replace(/\/\*[\s\S]*?\*\/|(?<=^|\s)\/\/.*$/gm, "");
  const from = new Map<string, string>();
  for (const [, clause, specifier] of code.matchAll(/\bimport\s+([\w$\s{},]+?)\s+from\s*["'](\.{1,2}\/[^"']+)["']/g)) {
    const file = resolveImport(entry, specifier!);
    if (!file) continue;
    for (const part of clause!.replace(/[{}]/g, ",").split(",")) {
      const name = part.trim().split(/\s+as\s+/).at(-1);
      if (name) from.set(name, file);
    }
  }
  const body = /\bscenes\s*:\s*\{([^{}]*)\}/.exec(code)?.[1];
  if (body === undefined) return undefined;
  const modules: Record<string, string> = {};
  for (const part of body.split(",").map((p) => p.trim()).filter(Boolean)) {
    const [, quoted, plain, component] = /^(?:["']([^"']+)["']|([\w$]+))(?:\s*:\s*([\w$]+))?$/.exec(part) ?? [];
    const file = from.get(component ?? plain ?? "");
    if (!file) return undefined;
    modules[quoted ?? plain!] = file;
  }
  if (!sceneIds.every((id) => modules[id])) return undefined;
  // A module that also gives something else to index.ts, such as the overlay, is not the business of one scene.
  const files = new Set(Object.values(modules));
  const rest = code.replace(/\bimport\b[^;]*?["'][^"']+["']/g, "").replace(body, "");
  const shared = [...from].some(([name, file]) => files.has(file) && new RegExp(`(?<![\\w$])${name.replace(/\$/g, "\\$")}(?![\\w$])`).test(rest));
  return shared ? undefined : modules;
}

/** narration.json without what only the ear notices: which file is played, how loud it is and who speaks. */
const narrationTiming = (json: string): string => {
  const { voice: _voice, lines = [], ...rest } = JSON.parse(json) as { voice?: unknown; lines?: Record<string, unknown>[] };
  return JSON.stringify([rest, lines.map(({ file: _file, source: _source, trim: _trim, ...line }) => line)]);
};

/** Files below `dir`, through links too: footage is often linked into public/. */
const servedFiles = (dir: string, below = ""): string[] =>
  existsSync(dir)
    ? readdirSync(path.join(dir, below)).flatMap((n) => {
        const f = below ? `${below}/${n}` : n;
        const s = statSync(path.join(dir, f), { throwIfNoEntry: false });
        return s?.isDirectory() ? servedFiles(dir, f) : s?.isFile() && !isLitter(f) ? [f] : [];
      })
    : [];

/** Digest of a file of any size, read in pieces: footage can be larger than memory. */
function fileDigest(file: string): string {
  const h = createHash("sha256");
  const fd = openSync(file, "r");
  const chunk = Buffer.allocUnsafe(1 << 22);
  try {
    for (let n = readSync(fd, chunk); n > 0; n = readSync(fd, chunk)) h.update(chunk.subarray(0, n));
  } finally {
    closeSync(fd);
  }
  return h.digest("hex");
}

const SOUND_FILE = /\.(?:mp3|wav|m4a|aac|ogg|opus|flac)$/i;
/** Code that draws from a sound file: the sound then belongs to the picture. */
const DRAWS_SOUND = /@remotion\/media-utils|\b(?:useAudioData|useWindowedAudioData|getAudioData|decodeAudioData)\b/;

export interface PictureDigests {
  /** What every frame depends on. */
  common: string;
  /** What only the frames of one scene depend on. */
  scenes: Record<string, string>;
}

/**
 * Fingerprints of the picture alone, for reusing rendered segments (core/render/node/segments.ts). Changing
 * the sound does not touch them. Where it cannot be sure, it counts too much rather than too little: every file
 * the browser could load (public/, except other projects) belongs to every frame.
 * Call it after syncAssets().
 */
export function pictureDigests(root: string, id: string, entry: string, sceneIds: readonly string[]): PictureDigests {
  const dir = path.dirname(entry);
  const own = (name: string) => path.join(dir, name);
  const modules = sceneModules(entry, sceneIds);
  const sceneFiles = new Set(Object.values(modules ?? {}));
  const direct = [...readFileSync(entry, "utf8").matchAll(SPECIFIER)].flatMap(([, s]) => resolveImport(entry, s!) ?? []);
  const data = [own("audio.json"), own("narration.json")];
  const common = importedFiles(...direct.filter((f) => !sceneFiles.has(f) && !data.includes(f)));
  const scenes = Object.fromEntries(sceneIds.map((s) => [s, modules ? importedFiles(modules[s]!) : new Set<string>()]));
  const code = new Set([entry, ...common, ...Object.values(scenes).flatMap((s) => [...s])]);
  const drawsSound = [...code].some((f) => /\.tsx?$/.test(f) && DRAWS_SOUND.test(readFileSync(f, "utf8")));

  const name = (f: string) => path.relative(root, f).split(path.sep).join("/");
  const text = (f: string): string | Buffer => (f === own("project.json") ? videoSettings(readFileSync(f, "utf8")) : contents(f));
  const list = (files: Iterable<string>) => [...new Set(files)].sort().flatMap((f) => [name(f), text(f)]);
  const narration = own("narration.json");
  const publicDir = path.join(root, "public");
  const served = servedFiles(publicDir)
    .filter((f) => (!f.startsWith("projects/") || f.startsWith(`projects/${id}/`)) && (drawsSound || !SOUND_FILE.test(f)))
    .sort()
    .flatMap((f) => [f, fileDigest(path.join(publicDir, f))]);
  const lock = path.join(root, "package-lock.json");
  return {
    common: sha([
      ...list([entry, ...common, ...(existsSync(lock) ? [lock] : [])]),
      ...served,
      // A scene that reads one of the two files itself gets it whole, through its own imports.
      direct.includes(narration) ? narrationTiming(readFileSync(narration, "utf8")) : "",
    ]),
    scenes: Object.fromEntries(Object.entries(scenes).map(([s, files]) => [s, sha(list(files))])),
  };
}

/** Folder of a library ref to an asset outside the project. */
const assetFolder = (ref: string): string | undefined => {
  const [, shared, pack, styleAsset] = /^asset:(?:shared\/([^/]+)|style\/([^/]+)\/([^/]+))$/.exec(ref) ?? [];
  return shared ? `assets/shared/${shared}` : pack ? `styles/${pack}/assets/${styleAsset}` : undefined;
};

/**
 * Everything outside the project's folder that its picture depends on: engine and Style Pack code it
 * imports, directly or not, the assets its resource plan names, the files and folders its sound comes from (`sound`), and the versions of the packages.
 * Imports through an index file count as a whole, so this may report a change that is not visible.
 */
export function sharedDigest(root: string, entry: string, refs: readonly string[], sound: readonly string[] = []): string {
  const own = path.dirname(entry) + path.sep;
  const code = [...importedFiles(entry)].filter((f) => !f.startsWith(own));
  const assets = [...refs.flatMap((ref) => assetFolder(ref) ?? []), ...sound].flatMap((source) => {
    const at = path.join(root, source);
    if (!existsSync(at)) return [];
    return statSync(at).isDirectory() ? filesIn(at).map((f) => path.join(at, f)) : [at];
  });
  const packages = path.join(root, "package.json");
  const dependencies = existsSync(packages) ? JSON.stringify((JSON.parse(readFileSync(packages, "utf8")) as { dependencies?: unknown }).dependencies ?? {}) : "";
  const files = [...new Set([...code, ...assets])].map((f) => ({ name: path.relative(root, f).split(path.sep).join("/"), f })).sort((a, b) => (a.name < b.name ? -1 : 1));
  return sha([dependencies, ...files.flatMap(({ name, f }) => [name, contents(f)])]);
}
