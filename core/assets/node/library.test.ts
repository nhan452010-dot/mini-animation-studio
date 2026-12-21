import { describe, expect, it } from "vitest";
import { mkdtempSync, mkdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { assetMetadata } from "../metadata";
import { assetInfo, publishModel, syncAssets } from "./library";

describe("shared models", () => {
  const { meta, file } = assetInfo(process.cwd(), "orbit-study");

  /** Temporary studio root holding one shared asset per id; the model file contains the id. */
  const studio = (...ids: string[]) => {
    const root = mkdtempSync(path.join(tmpdir(), "assets-test-"));
    for (const id of ids) {
      const dir = path.join(root, "assets/shared", id);
      mkdirSync(dir, { recursive: true });
      writeFileSync(path.join(dir, "metadata.json"), JSON.stringify({ ...meta, id }));
      writeFileSync(path.join(dir, meta.source), "");
      writeFileSync(path.join(dir, meta.file), id);
    }
    return root;
  };

  it("requires attribution and a local filename", () => {
    for (const invalid of [{ creator: "" }, { license: " " }, { source: "../model.py" }, { id: "../other" }]) {
      expect(assetMetadata.safeParse({ ...meta, ...invalid }).success).toBe(false);
    }
  });

  it("links the canonical file and refreshes the link after a rebuild", () => {
    const root = mkdtempSync(path.join(tmpdir(), "assets-test-"));
    const dir = path.join(root, "assets/shared", meta.id);
    mkdirSync(dir, { recursive: true });
    writeFileSync(path.join(dir, "metadata.json"), JSON.stringify(meta));
    writeFileSync(path.join(dir, meta.source), "");
    const model = path.join(dir, meta.file);
    writeFileSync(model, "first");
    const target = publishModel(root, meta.id);
    expect(statSync(target).ino).toBe(statSync(model).ino);
    expect(publishModel(root, meta.id)).toBe(target);
    writeFileSync(model + ".tmp", "next");
    renameSync(model + ".tmp", model);
    publishModel(root, meta.id);
    expect(readFileSync(target, "utf8")).toBe("next");
    expect(statSync(target).ino).toBe(statSync(model).ino);
  });

  it("publishes every asset and picks up a model that git replaced", () => {
    const root = studio("first", "second");
    const targets = syncAssets(root);
    expect(targets.map((t) => readFileSync(t, "utf8"))).toEqual(["first", "second"]);
    // git writes a new file instead of editing in place, which breaks the hard link.
    const model = path.join(root, "assets/shared/second", meta.file);
    rmSync(model);
    writeFileSync(model, "updated");
    expect(readFileSync(targets[1]!, "utf8")).toBe("second");
    syncAssets(root);
    expect(readFileSync(targets[1]!, "utf8")).toBe("updated");
  });

  it("does nothing without shared assets and names a broken one", () => {
    expect(syncAssets(studio())).toEqual([]);
    const root = studio("broken");
    rmSync(path.join(root, "assets/shared/broken/metadata.json"));
    expect(() => syncAssets(root)).toThrow('shared asset "broken"');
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
