import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { CORE_CAPABILITIES } from "./capabilities";

describe("capability registry", () => {
  it("documents exactly the capabilities the engine declares", () => {
    const doc = readFileSync("docs/CAPABILITY_REGISTRY.md", "utf8");
    const documented = [...doc.matchAll(/^\| `([a-z]+\.[a-z-]+)` \|/gm)].map((m) => m[1]);
    expect(documented.sort()).toEqual([...CORE_CAPABILITIES].sort());
  });
});
