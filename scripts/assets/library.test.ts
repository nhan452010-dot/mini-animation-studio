import { describe, expect, it } from "vitest";
import { mkdtempSync, mkdirSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { assetMetadata } from "../../core/assets/metadata";
import { assetInfo, publishModel } from "./library";

describe("shared models", () => {
  const { meta } = assetInfo(process.cwd(), "orbit-study");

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
});
