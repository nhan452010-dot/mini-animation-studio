import { linkSync, lstatSync, mkdirSync, readFileSync, renameSync } from "node:fs";
import { randomUUID } from "node:crypto";
import path from "node:path";
import { assetId, assetMetadata } from "../../core/assets/metadata";

function directory(dir: string) {
  if (!lstatSync(dir).isDirectory()) throw new Error(`Expected directory: ${dir}`);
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
    if (!lstatSync(dir, { throwIfNoEntry: false })) mkdirSync(dir);
    directory(dir);
  }
  const target = path.join(dir, meta.file);
  const current = lstatSync(target, { throwIfNoEntry: false });
  const source = lstatSync(file);
  if (current?.dev === source.dev && current.ino === source.ino) return target;
  const tmp = path.join(dir, randomUUID());
  linkSync(file, tmp);
  renameSync(tmp, target);
  return target;
}
