import { NEUTRAL_SOUND } from "../audio/schema";
import { describe, expect, it } from "vitest";
import {
  brokenManifest,
  cycleA,
  cycleB,
  futureEngine,
  futureSpec,
  healthyFixtures,
  needsMissingCapability,
  neutralBase100,
  neutralBase110,
  neutralVariant,
  sharedLib,
  type NeutralTokens,
} from "./__fixtures__/packs";
import { StyleRegistry } from "./registry";
import { StyleRegistryError, defineStylePack } from "./types";

const codes = (issues: { code: string }[]) => issues.map((i) => i.code);
const healthy = () => StyleRegistry.from(healthyFixtures, { engineVersion: "0.1.0" });

describe("registration and manifest validation", () => {
  it("accepts the healthy neutral fixtures without errors", () => {
    const result = healthy().checkAll();
    expect(result.rejected).toEqual([]);
    for (const r of result.reports) expect(r.issues.filter((i) => i.level === "error")).toEqual([]);
    expect(result.ok).toBe(true);
  });

  it("fills manifest defaults", () => {
    const pack = healthy().resolve("test-shared-lib");
    expect(pack.manifest.provides.characters).toEqual([]);
    expect(pack.manifest.qa.thresholds).toEqual({});
    expect(pack.manifest.requires.capabilities).toEqual([]);
    expect(pack.manifest.provides.transitions[0]?.status).toBe("validated");
  });

  it("reports invalid manifests with paths instead of throwing", () => {
    const registry = new StyleRegistry();
    const res = registry.register(brokenManifest);
    expect(res.ok).toBe(false);
    const paths = res.issues.map((i) => i.path);
    expect(paths).toEqual(expect.arrayContaining(["id", "version", "status", "displayName", "description"]));
    expect(registry.list()).toEqual([]);
    expect(registry.rejectedIssues.length).toBe(res.issues.length);
  });

  it("rejects unsupported spec versions with a dedicated code", () => {
    const res = new StyleRegistry().register(futureSpec);
    expect(codes(res.issues)).toEqual(["SPEC_UNSUPPORTED"]);
  });

  it("rejects a duplicate id@version", () => {
    const registry = new StyleRegistry();
    registry.register(neutralBase100);
    const res = registry.register(neutralBase100);
    expect(codes(res.issues)).toEqual(["DUPLICATE_VERSION"]);
    expect(registry.versions("test-neutral-base")).toEqual(["1.0.0"]);
  });

  it("rejects unknown manifest keys (strict schema)", () => {
    const res = new StyleRegistry().register({
      manifest: { ...neutralBase100.manifest, id: "test-extra-key", colour: "red" },
    });
    expect(res.ok).toBe(false);
    expect(codes(res.issues)).toContain("MANIFEST_INVALID");
  });

  it("rejects paths that escape the pack directory", () => {
    const res = new StyleRegistry().register({
      manifest: { ...neutralBase100.manifest, id: "test-escape", tokens: "../secrets.json" },
    });
    expect(res.issues.some((i) => i.path === "tokens")).toBe(true);
  });
});

describe("declared vs implemented resources", () => {
  it("errors for a declared implemented resource with no implementation, warns for undeclared ones", () => {
    const pack = defineStylePack({
      manifest: {
        ...neutralBase100.manifest,
        id: "test-missing-impl",
        provides: {
          components: [
            { id: "ready", status: "validated" },
            { id: "sketch", status: "experimental" },
            { id: "idea", status: "research" },
            { id: "data-only", status: "production", file: "presets/data.json" },
          ],
        },
      },
      resources: { components: { extra: 1 } },
    });
    const res = new StyleRegistry().register(pack);
    const byId = Object.fromEntries(res.issues.map((i) => [i.message.split(" ")[1], i]));
    expect(byId["components/ready"]?.level).toBe("error");
    expect(byId["components/sketch"]?.level).toBe("warning");
    expect(byId["components/idea"]).toBeUndefined();
    expect(byId["components/data-only"]).toBeUndefined();
    expect(res.issues.find((i) => i.code === "RESOURCE_UNDECLARED")?.message).toContain("components/extra");
    expect(res.ok).toBe(false);
  });

  it("skips the implementation check for manifest-only registration", () => {
    const res = new StyleRegistry().register({ manifest: neutralBase100.manifest }, { manifestOnly: true });
    expect(res.issues).toEqual([]);
  });
});

describe("versions", () => {
  it("keeps several versions and resolves the highest that satisfies a range", () => {
    const registry = healthy();
    expect(registry.versions("test-neutral-base")).toEqual(["1.1.0", "1.0.0"]);
    expect(registry.resolve("test-neutral-base").manifest.version).toBe("1.1.0");
    expect(registry.resolve("test-neutral-base", "~1.0.0").manifest.version).toBe("1.0.0");
    expect(registry.resolve("test-neutral-base", "1.0.0").manifest.version).toBe("1.0.0");
  });

  it("throws precise errors for missing styles and unsatisfied versions", () => {
    const registry = healthy();
    expect(() => registry.resolve("nope")).toThrowError(/not installed/);
    try {
      registry.resolve("test-neutral-base", "^2.0.0");
      expect.unreachable();
    } catch (err) {
      expect(err).toBeInstanceOf(StyleRegistryError);
      expect((err as StyleRegistryError).code).toBe("VERSION_NOT_SATISFIED");
      expect((err as Error).message).toContain("1.1.0, 1.0.0");
    }
  });
});

describe("compatibility and dependency graph", () => {
  it("reports an incompatible engine range", () => {
    const registry = StyleRegistry.from([futureEngine], { engineVersion: "0.1.0" });
    expect(codes(registry.check("test-future-engine").issues)).toContain("ENGINE_INCOMPATIBLE");
  });

  it("reports missing capabilities", () => {
    const registry = StyleRegistry.from([needsMissingCapability]);
    const report = registry.check("test-needs-capability");
    expect(report.ok).toBe(false);
    expect(report.issues[0]?.message).toContain("render.gpu-raytracing");
  });

  it("orders dependencies before dependants", () => {
    const report = healthy().check("test-neutral-variant");
    expect(report.ok).toBe(true);
    expect(report.loadOrder).toEqual(["test-neutral-base@1.1.0", "test-shared-lib@1.2.0", "test-neutral-variant@1.0.0"]);
  });

  it("reports missing extends and dependency targets", () => {
    const registry = StyleRegistry.from([neutralVariant]);
    expect(codes(registry.check("test-neutral-variant").issues).sort()).toEqual([
      "DEPENDENCY_MISSING",
      "EXTENDS_MISSING",
    ]);
  });

  it("detects dependency cycles", () => {
    const registry = StyleRegistry.from([cycleA, cycleB]);
    const report = registry.check("test-cycle-a");
    expect(codes(report.issues)).toContain("DEPENDENCY_CYCLE");
    expect(report.issues.find((i) => i.code === "DEPENDENCY_CYCLE")?.message).toContain(
      "test-cycle-a@1.0.0 -> test-cycle-b@1.0.0 -> test-cycle-a@1.0.0",
    );
  });
});

describe("resource resolution", () => {
  it("prefers the pack's own resource over its parent and shared libraries", () => {
    const r = healthy().resolveResource<{ key: number }>("test-neutral-variant", "lighting", "key-fill-rim");
    expect(r.from).toBe("test-neutral-variant@1.0.0");
    expect(r.value.key).toBe(0.8);
  });

  it("falls back to the extends chain, then to dependencies", () => {
    const registry = healthy();
    const camera = registry.resolveResource("test-neutral-variant", "camera", "static-wide");
    expect(camera.from).toBe("test-neutral-base@1.1.0");
    const transition = registry.resolveResource("test-neutral-variant", "transitions", "cross-dissolve");
    expect(transition.from).toBe("test-shared-lib@1.2.0");
    expect(transition.searched).toEqual(["test-neutral-variant@1.0.0", "test-neutral-base@1.1.0", "test-shared-lib@1.2.0"]);
  });

  it("warns when a deprecated resource is used", () => {
    const r = healthy().resolveResource("test-neutral-base", "components", "old-label");
    expect(r.warnings[0]?.code).toBe("RESOURCE_DEPRECATED");
    expect(r.warnings[0]?.message).toContain("use components/label");
  });

  it("throws RESOURCE_NOT_FOUND with the search path", () => {
    expect(() => healthy().resolveResource("test-neutral-variant", "characters", "hero")).toThrowError(
      /searched test-neutral-variant@1\.0\.0, test-neutral-base@1\.1\.0, test-shared-lib@1\.2\.0/,
    );
  });

  it("lists the merged resource view with the winning pack per id", () => {
    const list = healthy().listResources("test-neutral-variant", "lighting");
    expect(list).toEqual([
      expect.objectContaining({ id: "key-fill-rim", from: "test-neutral-variant@1.0.0", implemented: true }),
    ]);
  });

  it("deep-merges tokens along the extends chain", () => {
    const tokens = healthy().resolveTokens<NeutralTokens>("test-neutral-variant");
    expect(tokens.color.accent).toBe("#a9a9c8");
    expect(tokens.color.background).toBe("#1e1e22");
    expect(tokens.label).toBe("variant 1.0.0");
    expect(tokens.spacing.unit).toBe(8);
  });
});

describe("project and scene selection", () => {
  it("locks an exact version and resolves secondary styles", () => {
    const sel = healthy().resolveSelection({
      primaryStyle: "test-neutral-variant",
      styleVersion: "1.0.0",
      secondaryStyles: ["test-neutral-base@~1.0.0"],
    });
    expect(sel.locked).toBe(true);
    expect(sel.secondary.map((p) => p.key)).toEqual(["test-neutral-base@1.0.0"]);
    expect(sel.issues.filter((i) => i.level === "error")).toEqual([]);
  });

  it("warns when the project uses a range instead of a pinned version", () => {
    const sel = healthy().resolveSelection({ primaryStyle: "test-neutral-base", styleVersion: "^1.0.0" });
    expect(sel.locked).toBe(false);
    expect(sel.primary.manifest.version).toBe("1.1.0");
    expect(codes(sel.issues)).toContain("VERSION_NOT_LOCKED");
  });

  it("requires both styles to allow mixing", () => {
    const sel = healthy().resolveSelection({
      primaryStyle: "test-neutral-variant",
      styleVersion: "1.0.0",
      secondaryStyles: [{ id: "test-shared-lib", version: "^1.0.0" }],
    });
    expect(codes(sel.issues)).toContain("STYLE_NOT_MIXABLE");
  });

  it("resolves scene-level styles only from the declared selection", () => {
    const registry = healthy();
    const sel = registry.resolveSelection({
      primaryStyle: "test-neutral-variant",
      styleVersion: "1.0.0",
      secondaryStyles: [{ id: "test-neutral-base", version: "1.0.0" }],
    });
    expect(registry.resolveSceneStyle(sel).key).toBe("test-neutral-variant@1.0.0");
    expect(registry.resolveSceneStyle(sel, "test-neutral-base").key).toBe("test-neutral-base@1.0.0");
    expect(() => registry.resolveSceneStyle(sel, "test-shared-lib")).toThrowError(/not the project's primary style/);
  });

  it("rejects malformed selections", () => {
    expect(() => healthy().resolveSelection({ primaryStyle: "Bad Id", styleVersion: "1" })).toThrowError(
      StyleRegistryError,
    );
  });
});

describe("fixtures sanity", () => {
  it("are neutral test packs, never artistic styles", () => {
    for (const f of [neutralBase100, neutralBase110, sharedLib, neutralVariant]) {
      expect((f.manifest as { id: string }).id.startsWith("test-")).toBe(true);
    }
  });
});

describe("sound identity", () => {
  const pack = (id: string, extra: object = {}) => ({ manifest: { specVersion: 1, id, displayName: id, description: id, version: "1.0.0", status: "experimental", engine: "*", ...extra } });
  it("comes from the pack or the nearest one it extends", () => {
    const loud = { ...NEUTRAL_SOUND, master: { targetLufs: -10, maxTruePeakDb: -1 } };
    const registry = StyleRegistry.from([pack("base", { sound: loud }), pack("child", { extends: { id: "base", version: "*" } }), pack("own", { extends: { id: "base", version: "*" }, sound: NEUTRAL_SOUND }), pack("silent")]);
    expect(registry.resolveSound("child")).toEqual({ identity: loud, from: "base" });
    expect(registry.resolveSound("own")).toEqual({ identity: NEUTRAL_SOUND, from: "own" });
    expect(registry.resolveSound("silent")).toBeUndefined();
    expect(StyleRegistry.from([pack("bad", { sound: { levels: {} } })]).rejectedIssues.length).toBeGreaterThan(0);
  });
});
