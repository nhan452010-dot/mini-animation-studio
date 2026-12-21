/**
 * Node-only: reads the canonical shared assets (assets/shared/<id>/) and publishes their models to
 * public/assets/shared/<id>/, which is generated and gitignored. bundleStudio() and
 * remotion.config.ts call syncAssets(), so a render never sees a missing or outdated model.
 */
import { copyFileSync, linkSync, lstatSync, mkdirSync, readdirSync, readFileSync, renameSync } from "node:fs";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { assetId, assetMetadata } from "../metadata";

function directory(dir: string) {
  if (!lstatSync(dir).isDirectory()) throw new Error(`Expected directory: ${dir}`);
}

/** Ids of all shared assets, sorted. */
export function sharedAssetIds(root: string): string[] {
  const dir = path.join(root, "assets/shared");
  if (!lstatSync(dir, { throwIfNoEntry: false })) return [];
  return readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();
}

export function assetInfo(root: string, id: string) {
  const dir = path.join(root, "assets/shared", assetId.parse(id));
  directory(dir);
  const meta = assetMetadata.parse(JSON.parse(readFileSync(path.join(dir, "metadata.json"), "utf8")));
  if (meta.id !== id) throw new Error(`Metadata id must match folder ${id}`);
  if (!lstatSync(path.join(dir, meta.source)).isFile()) throw new Error("Expected source file");
  return { meta, file: path.join(dir, meta.file) };
}

export function publishModel(root: string, id: string) {
  const { file, meta } = assetInfo(root, id);
  if (!lstatSync(file).isFile()) throw new Error("Expected regular model file");
  let dir = root;
  for (const segment of ["public", "assets", "shared", id]) {
    dir = path.join(dir, segment);
    mkdirSync(dir, { recursive: true });
    directory(dir);
  }
  const target = path.join(dir, meta.file);
  const current = lstatSync(target, { throwIfNoEntry: false });
  const source = lstatSync(file);
  if (current?.dev === source.dev && current.ino === source.ino) return target;
  const tmp = path.join(dir, randomUUID());
  try {
    linkSync(file, tmp);
  } catch {
    // No hard links here (other filesystem, or a drive that does not support them).
    copyFileSync(file, tmp);
  }
  renameSync(tmp, target);
  return target;
}

/** Publishes every shared model. Cheap when nothing changed, so it can run before each render. */
export function syncAssets(root: string): string[] {
  return sharedAssetIds(root).map((id) => {
    try {
      return publishModel(root, id);
    } catch (error) {
      throw new Error(`Cannot publish shared asset "${id}": ${(error as Error).message}`, { cause: error });
    }
  });
}
