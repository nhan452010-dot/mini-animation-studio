import { describe, expect, it } from "vitest";
import { existsSync, mkdtempSync, mkdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { assetMetadata, type AssetScope } from "../metadata";
import { assetInfo, listAssets, loadAsset, syncAssets, undeclaredFiles } from "./library";

describe("asset library", () => {
  const { meta, file } = assetInfo(process.cwd(), "orbit-study");

  /** Temporary studio root with assets given as "shared/<id>", "style/<pack>/<id>" or "project/<id>/<id>". */
  const studio = (...assets: string[]) => {
    const root = mkdtempSync(path.join(tmpdir(), "assets-test-"));
    for (const a of assets) {
      const [scope, ...rest] = a.split("/") as [AssetScope, ...string[]];
      const id = rest.pop()!;
      const owner = rest[0];
      const dir = path.join(root, scope === "shared" ? "assets/shared" : `${scope}s/${owner}/assets`, id);
      mkdirSync(dir, { recursive: true });
      writeFileSync(path.join(dir, "metadata.json"), JSON.stringify({ ...meta, id, scope, owner }));
      for (const f of meta.files) writeFileSync(path.join(dir, f.path), id);
    }
    return root;
  };
  const published = (root: string, p: string) => path.join(root, "public", p);

  it("requires provenance, rights and local paths", () => {
    const ok = (patch: object) => assetMetadata.safeParse({ ...meta, ...patch }).success;
    expect(ok({})).toBe(true);
    for (const invalid of [
      { id: "../other" },
      { version: "1.0" },
      { rights: { license: " ", commercialUse: true } },
      { source: { kind: "handmade", creator: "" } },
      { source: { kind: "ai-generated", creator: "x" } }, // no origin
      { files: [{ path: "../model.glb", role: "main" }] },
      { files: [{ path: "model.glb", role: "source" }] }, // no main file
      { files: [...meta.files, { path: "b.glb", role: "main" }] },
      { files: [...meta.files, { path: "b.glb", role: "lod" }] },
      { technical: {} }, // a model without units
      { compatibleStyles: [] },
      { scope: "project" }, // no owner
      { owner: "someone" }, // shared with an owner
    ]) {
      expect(ok(invalid), JSON.stringify(invalid)).toBe(false);
    }
  });

  it("asks for a reviewer, a preview and commercial rights before an asset counts as approved", () => {
    const approved = {
      ...meta,
      status: "approved",
      review: { by: "Owner", date: "2026-12-22" },
      files: [...meta.files, { path: "preview.png", role: "preview" }],
    };
    expect(assetMetadata.safeParse(approved).success).toBe(true);
    for (const patch of [{ review: undefined }, { files: meta.files }, { rights: { ...meta.rights, commercialUse: false } }]) {
      expect(assetMetadata.safeParse({ ...approved, ...patch }).success).toBe(false);
    }
  });

  it("links the canonical file and refreshes the link after a rebuild", () => {
    const root = studio("shared/first");
    const model = path.join(root, "assets/shared/first/model.glb");
    const target = published(root, "assets/shared/first/model.glb");
    expect(syncAssets(root)).toEqual([target]);
    expect(statSync(target).ino).toBe(statSync(model).ino);
    writeFileSync(model + ".tmp", "next");
    renameSync(model + ".tmp", model);
    syncAssets(root);
    expect(readFileSync(target, "utf8")).toBe("next");
    expect(statSync(target).ino).toBe(statSync(model).ino);
  });

  it("publishes every scope to its own place, without source files", () => {
    const root = studio("shared/a", "style/some-style/b", "project/some-video/c");
    expect(syncAssets(root)).toEqual(
      ["assets/shared/a/model.glb", "styles/some-style/b/model.glb", "projects/some-video/c/model.glb"].map((p) => published(root, p)),
    );
    expect(existsSync(published(root, "assets/shared/a/generate.py"))).toBe(false);
  });

  it("picks up a model that git replaced and removes one that is gone", () => {
    const root = studio("shared/first", "shared/second", "project/video/voice");
    syncAssets(root);
    // git writes a new file instead of editing in place, which breaks the hard link.
    const model = path.join(root, "assets/shared/second/model.glb");
    rmSync(model);
    writeFileSync(model, "updated");
    rmSync(path.join(root, "assets/shared/first"), { recursive: true });
    rmSync(path.join(root, "projects/video"), { recursive: true });
    writeFileSync(path.join(root, "public/keep.txt"), "not generated");
    syncAssets(root);
    expect(readFileSync(published(root, "assets/shared/second/model.glb"), "utf8")).toBe("updated");
    expect(existsSync(published(root, "assets/shared/first"))).toBe(false);
    expect(existsSync(published(root, "projects"))).toBe(false);
    expect(existsSync(published(root, "keep.txt"))).toBe(true);
  });

  it("does nothing without assets and names a broken one", () => {
    expect(syncAssets(studio())).toEqual([]);
    const root = studio("shared/broken");
    rmSync(path.join(root, "assets/shared/broken/metadata.json"));
    expect(() => syncAssets(root)).toThrow('shared asset "broken"');
    const moved = studio("project/one/clip");
    renameSync(path.join(moved, "projects/one"), path.join(moved, "projects/two"));
    expect(() => syncAssets(moved)).toThrow('asset "clip" of project "two"');
    const incomplete = studio("shared/incomplete");
    rmSync(path.join(incomplete, "assets/shared/incomplete/model.glb"));
    expect(() => syncAssets(incomplete)).toThrow("model.glb");
  });

  it("reports files that metadata.json does not list", () => {
    const root = studio("shared/a");
    writeFileSync(path.join(root, "assets/shared/a/notes.txt"), "");
    expect(undeclaredFiles(loadAsset(listAssets(root)[0]!))).toEqual(["notes.txt"]);
  });

  it("keeps the sample's colours (Blender 5 drops viewport colours on export)", () => {
    const glb = readFileSync(file);
    const json = JSON.parse(glb.toString("utf8", 20, 20 + glb.readUInt32LE(12))) as {
      materials: { name: string; pbrMetallicRoughness: { baseColorFactor?: number[] } }[];
    };
    const colour = (name: string) => json.materials.find((m) => m.name === name)?.pbrMetallicRoughness.baseColorFactor?.map((c) => Math.round(c * 100) / 100);
    expect(colour("Core")).toEqual([0.03, 0.5, 0.65, 1]);
    expect(colour("Ring 0")).toEqual([0.96, 0.46, 0.12, 1]);
  });
});
