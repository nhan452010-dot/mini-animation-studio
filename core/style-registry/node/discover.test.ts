import path from "node:path";
import { describe, expect, it } from "vitest";
import { discoverStylePacks, registryFromDisk } from "./discover";

const FIXTURES = path.resolve(__dirname, "../__fixtures__/styles-dir");

describe("discoverStylePacks", () => {
  const found = discoverStylePacks(FIXTURES);
  const byDir = Object.fromEntries(found.map((d) => [path.basename(d.dir), d]));

  it("finds pack directories and skips '_' directories", () => {
    expect(Object.keys(byDir).sort()).toEqual(["broken-json", "test-disk-base", "test-missing-file", "wrong-dir"]);
  });

  it("accepts a valid pack whose files exist", () => {
    expect(byDir["test-disk-base"]?.issues).toEqual([]);
    expect(byDir["test-disk-base"]?.manifest?.provenance?.origin).toContain("original");
  });

  it("reports unparsable JSON", () => {
    expect(byDir["broken-json"]?.issues[0]?.code).toBe("MANIFEST_INVALID");
    expect(byDir["broken-json"]?.manifest).toBeUndefined();
  });

  it("reports missing referenced files", () => {
    const paths = byDir["test-missing-file"]?.issues.map((i) => i.path);
    expect(paths).toEqual(["tokens", "docs.artBible"]);
  });

  it("warns when the directory name differs from the style id", () => {
    expect(byDir["wrong-dir"]?.issues.map((i) => i.code)).toEqual(["DIRECTORY_MISMATCH"]);
  });

  it("returns nothing for a missing styles directory", () => {
    expect(discoverStylePacks(path.join(FIXTURES, "does-not-exist"))).toEqual([]);
  });
});

describe("registryFromDisk", () => {
  it("registers valid manifests without loading runtime code", () => {
    const { registry } = registryFromDisk(FIXTURES);
    expect(registry.list().map((p) => p.key)).toEqual([
      "test-disk-base@0.2.0",
      "test-missing-file@0.1.0",
      "test-other-name@0.1.0",
    ]);
    expect(registry.resolve("test-disk-base").hasRuntime).toBe(false);
    expect(registry.check("test-disk-base").ok).toBe(true);
  });
});
