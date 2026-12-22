/**
 * Node-only: reads the canonical assets of every scope and publishes their files to public/, which is
 * generated and gitignored. bundleStudio() and remotion.config.ts call syncAssets(), so a render
 * never sees a missing, outdated or deleted file.
 */
import { copyFileSync, existsSync, linkSync, lstatSync, mkdirSync, readdirSync, readFileSync, renameSync, rmdirSync, rmSync } from "node:fs";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { assetId, assetMetadata, isPublished, mainFile, publicAssetDir, type AssetMetadata, type AssetScope } from "../metadata";

export const METADATA_FILE = "metadata.json";
/** Folders in public/ that belong to syncAssets(): anything else inside them is removed. */
const GENERATED = ["assets/shared", "styles", "projects"];

export interface AssetLocation {
  scope: AssetScope;
  owner?: string;
  id: string;
  /** Absolute asset folder. */
  dir: string;
}
export interface LoadedAsset extends AssetLocation {
  meta: AssetMetadata;
}

function directory(dir: string) {
  if (!lstatSync(dir).isDirectory()) throw new Error(`Expected directory: ${dir}`);
}

const subfolders = (dir: string): string[] =>
  existsSync(dir)
    ? readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory() && !/^[._]/.test(d.name)).map((d) => d.name).sort()
    : [];

/** Every asset folder of the studio: shared first, then by Style Pack, then by project. */
export function listAssets(root: string): AssetLocation[] {
  const within = (scope: AssetScope, base: string, owner?: string): AssetLocation[] =>
    subfolders(path.join(root, base)).map((id) => ({ scope, owner, id, dir: path.join(root, base, id) }));
  return [
    ...within("shared", "assets/shared"),
    ...subfolders(path.join(root, "styles")).flatMap((s) => within("style", `styles/${s}/assets`, s)),
    ...subfolders(path.join(root, "projects")).flatMap((p) => within("project", `projects/${p}/assets`, p)),
  ];
}

export const describeAsset = (a: Pick<AssetLocation, "scope" | "owner" | "id">): string =>
  a.scope === "shared" ? `shared asset "${a.id}"` : `asset "${a.id}" of ${a.scope} "${a.owner}"`;

/** Reads and validates one asset; throws when the metadata is invalid or a listed file is missing. */
export function loadAsset(location: AssetLocation): LoadedAsset {
  const { dir, id, scope, owner } = location;
  directory(dir);
  const parsed = assetMetadata.safeParse(JSON.parse(readFileSync(path.join(dir, METADATA_FILE), "utf8")));
  if (!parsed.success) {
    throw new Error(`${METADATA_FILE} is invalid: ${parsed.error.issues.map((i) => `${i.path.join(".") || "(root)"}: ${i.message}`).join("; ")}`);
  }
  const meta = parsed.data;
  if (meta.id !== id) throw new Error(`Metadata id must match folder ${id}`);
  if (meta.scope !== scope || meta.owner !== owner) {
    throw new Error(`Metadata says scope "${meta.scope}"${meta.owner ? ` of "${meta.owner}"` : ""}, but the folder is ${owner ? `${scope} "${owner}"` : scope}`);
  }
  for (const f of meta.files) {
    if (!lstatSync(path.join(dir, f.path), { throwIfNoEntry: false })?.isFile()) throw new Error(`Expected regular file ${f.path}`);
  }
  return { ...location, meta };
}

export const assetSize = (a: LoadedAsset): number =>
  a.meta.files.filter(isPublished).reduce((sum, f) => sum + lstatSync(path.join(a.dir, f.path)).size, 0);

/** Files in the asset folder that metadata.json does not list. */
export function undeclaredFiles(a: LoadedAsset): string[] {
  const listed = new Set([METADATA_FILE, ...a.meta.files.map((f) => f.path)]);
  return readdirSync(a.dir, { withFileTypes: true, recursive: true })
    .filter((e) => e.isFile())
    .map((e) => path.relative(a.dir, path.join(e.parentPath, e.name)).split(path.sep).join("/"))
    .filter((f) => !listed.has(f))
    .sort();
}

// ---------------------------------------------------------------- shared models (assets:compress)

export const sharedAssetIds = (root: string): string[] => subfolders(path.join(root, "assets/shared"));

export function assetInfo(root: string, id: string) {
  const asset = loadAsset({ scope: "shared", id: assetId.parse(id), dir: path.join(root, "assets/shared", id) });
  return { meta: asset.meta, file: path.join(asset.dir, mainFile(asset.meta)) };
}

// ---------------------------------------------------------------- publishing

/** Creates root/<relative> and checks that no part of it is a link pointing elsewhere. */
function ensureDir(root: string, relative: string): string {
  let dir = root;
  for (const segment of relative.split("/")) {
    dir = path.join(dir, segment);
    mkdirSync(dir, { recursive: true });
    directory(dir);
  }
  return dir;
}

function publishFile(root: string, source: string, relative: string): string {
  const dir = ensureDir(root, path.posix.dirname(relative));
  const target = path.join(root, relative);
  const current = lstatSync(target, { throwIfNoEntry: false });
  const from = lstatSync(source);
  if (current?.dev === from.dev && current.ino === from.ino) return target;
  const tmp = path.join(dir, `.${randomUUID()}`);
  try {
    linkSync(source, tmp);
  } catch {
    // No hard links here (other filesystem, or a drive that does not support them).
    copyFileSync(source, tmp);
  }
  renameSync(tmp, target);
  return target;
}

export function publishAsset(root: string, asset: LoadedAsset): string[] {
  const dir = `public/${publicAssetDir(asset.scope, asset.owner, asset.id)}`;
  return asset.meta.files.filter(isPublished).map((f) => publishFile(root, path.join(asset.dir, f.path), `${dir}/${f.path}`));
}

/** Removes published files whose source is gone, so a stale reference fails instead of rendering. */
function prune(root: string, expected: ReadonlySet<string>) {
  const visit = (dir: string) => {
    for (const e of readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name);
      if (e.isDirectory()) visit(p);
      // Another process may be publishing: leave its temporary files alone.
      else if (!expected.has(p) && !e.name.startsWith(".")) rmSync(p, { force: true });
    }
    if (!readdirSync(dir).length) rmdirSync(dir);
  };
  for (const g of GENERATED) {
    const dir = path.join(root, "public", g);
    if (lstatSync(dir, { throwIfNoEntry: false })?.isDirectory()) visit(dir);
  }
}

/** Publishes every asset. Cheap when nothing changed, so it can run before each render. */
export function syncAssets(root: string): string[] {
  const published = listAssets(root).flatMap((location) => {
    try {
      return publishAsset(root, loadAsset(location));
    } catch (error) {
      throw new Error(`Cannot publish ${describeAsset(location)}: ${(error as Error).message}`, { cause: error });
    }
  });
  prune(root, new Set(published));
  return published;
}
