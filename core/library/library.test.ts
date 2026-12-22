import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { assetMetadata, type AssetMetadataInput } from "../assets/metadata";
import { CORE_CAPABILITIES } from "../capabilities";
import { StyleRegistry } from "../style-registry";
import { healthyFixtures } from "../style-registry/__fixtures__/packs";
import { assetCard, capabilityCards, styleCards } from "./cards";
import { checkAssetGraph, checkResourcePlan, undecided } from "./check";
import { ResourcePlanSchema, type ResourcePlanInput } from "./plan";
import { searchLibrary } from "./search";
import type { ResourceCard } from "./types";

const registry = StyleRegistry.from(healthyFixtures);
const asset = (patch: Partial<AssetMetadataInput> = {}) =>
  assetMetadata.parse({
    schema: 2, id: "crate", name: "Wooden crate", type: "model", version: "1.0.0", scope: "shared", status: "experimental",
    source: { kind: "procedural", creator: "Studio" }, rights: { license: "CC0-1.0", commercialUse: true }, compatibleStyles: ["*"],
    files: [{ path: "model.glb", role: "main" }], technical: { units: "m", up: "Y" }, ...patch,
  });
const cards: ResourceCard[] = [
  ...capabilityCards(readFileSync("docs/CAPABILITY_REGISTRY.md", "utf8")),
  ...styleCards(registry),
  assetCard(asset(), "assets/shared/crate"),
  assetCard(asset({ id: "voice", name: "Voice", type: "audio", scope: "project", owner: "other-video" }), "projects/other-video/assets/voice"),
  { ref: "project:other-video/glow-ring", layer: "project", category: "components", name: "glow ring", description: "Ring that glows", location: "projects/other-video/scenes/Ring.tsx", status: "experimental", styles: ["*"], tags: [] },
];
const refs = (o: Parameters<typeof searchLibrary>[1]) => searchLibrary(cards, o).map((h) => h.card.ref);

describe("resource cards", () => {
  it("reads every engine capability from the registry document, whatever the table's columns", () => {
    const core = cards.filter((c) => c.layer === "core");
    expect(core.map((c) => c.ref.slice(5)).sort()).toEqual([...CORE_CAPABILITIES].sort());
    for (const c of core) expect(c.description && c.location && c.status, c.ref).toBeTruthy();
    const spring = core.find((c) => c.ref === "core:animation.spring")!;
    expect(spring).toMatchObject({ location: "core/animation/spring.ts", status: "validated", example: "springFromDuration(0.6, 0.2)" });
    expect(spring.limitations).toBeUndefined();
  });

  it("keeps pipes inside code and refuses an unknown maturity word", () => {
    const table = (maturity: string) => `### X (\`core/x/\`)\n\n| Capability id | What | Location | Maturity |\n|---|---|---|---|\n| \`x.y\` | \`a | b\` | \`y.ts\` | ${maturity} |\n`;
    expect(capabilityCards(table("Validated"))).toMatchObject([{ description: "a | b", location: "core/x/y.ts", status: "validated" }]);
    expect(() => capabilityCards(table("Great"))).toThrow("Great");
  });

  it("lists a pack's resources for the packs that inherit from it", () => {
    const label = cards.find((c) => c.ref === "style:test-neutral-base/components/label")!;
    expect(label.styles.sort()).toEqual(["test-neutral-base", "test-neutral-variant"]);
  });
});

describe("library search", () => {
  it("answers in search order: engine, style, assets, other projects", () => {
    expect(refs({ query: "crate" })).toEqual(["asset:shared/crate"]);
    const layers = searchLibrary(cards).map((h) => h.card.layer);
    expect(layers).toEqual([...layers].sort((a, b) => ["core", "style", "asset", "project"].indexOf(a) - ["core", "style", "asset", "project"].indexOf(b)));
  });

  it("matches plurals and ignores diacritics, but not every word that starts alike", () => {
    expect(refs({ query: "crates" })).toContain("asset:shared/crate");
    expect(refs({ query: "cráte" })).toContain("asset:shared/crate");
    expect(refs({ query: "spectrum" })).not.toContain("core:style.registry"); // "spec"
  });

  it("filters by style, maturity and category, and hides deprecated and private things", () => {
    expect(refs({ query: "key fill rim", styles: ["test-neutral-base"] })).not.toContain("style:test-neutral-variant/lighting/key-fill-rim");
    expect(refs({ minStatus: "validated" })).not.toContain("asset:shared/crate");
    expect(refs({ category: "model" })).toEqual(["asset:shared/crate"]);
    expect(refs({})).not.toContain("style:test-neutral-base/components/old-label");
    expect(refs({})).not.toContain("asset:project/other-video/voice");
    expect(refs({ project: "other-video" })).toContain("asset:project/other-video/voice");
  });
});

describe("resource plan", () => {
  const need = (patch: object) => ({ id: "thing", need: "A thing", category: "components", searched: ["thing"], decision: "create", reason: "Nothing fits", output: "scenes/Thing.tsx", ...patch });
  const parses = (patch: object) => ResourcePlanSchema.safeParse({ needs: [need(patch)] }).success;
  const passed = { pass: true, evidence: "seen in a render" };
  const checks = { general: passed, technical: passed, visual: passed, documented: passed, metadata: passed };
  const review = { by: "Reviewer", date: "2026-12-22", notes: "Fine" };

  it("asks for a search, a reason and a result", () => {
    expect(parses({})).toBe(true);
    for (const bad of [{ searched: [] }, { reason: undefined }, { output: undefined }, { output: "../elsewhere.tsx" }, { ref: "core:animation.spring" }, { decision: "reuse", output: undefined }]) {
      expect(parses(bad), JSON.stringify(bad)).toBe(false);
    }
    expect(parses({ decision: "open", searched: [], reason: undefined, output: undefined })).toBe(true);
    expect(parses({ decision: "drop", searched: [], output: undefined })).toBe(true);
  });

  it("does not let anything be promoted without all five checks and a reviewer", () => {
    const promotion = { state: "approved", target: "core", styles: ["*"], checks, review };
    expect(parses({ promotion })).toBe(true);
    expect(parses({ promotion: { ...promotion, review: undefined } })).toBe(false);
    expect(parses({ promotion: { ...promotion, checks: { ...checks, visual: { pass: false, evidence: "flickers" } } } })).toBe(false);
    expect(parses({ promotion: { ...promotion, checks: { general: passed } } })).toBe(false);
    expect(parses({ promotion: { ...promotion, state: "promoted" } })).toBe(false); // no ref
    expect(parses({ promotion: { state: "declined" } })).toBe(false); // no review
    expect(parses({ decision: "reuse", ref: "core:animation.spring", output: undefined, promotion })).toBe(false);
  });

  const codes = (patch: object, styles = ["test-neutral-base"]) =>
    checkResourcePlan(ResourcePlanSchema.parse({ needs: [need(patch)] } as ResourcePlanInput), { cards, project: "my-video", styles }).map((i) => `${i.level} ${i.code}`);

  it("compares decisions with what the library holds", () => {
    const reuse = (ref: string) => ({ decision: "reuse", ref, output: undefined });
    expect(codes(reuse("core:animation.spring"))).toEqual([]);
    expect(codes(reuse("core:animation.nothing"))).toEqual(["error REF_UNKNOWN"]);
    expect(codes(reuse("style:test-neutral-variant/motion/slow-drift"))).toEqual(["error REF_STYLE"]);
    expect(codes(reuse("style:test-neutral-base/components/label"), ["test-neutral-variant"])).toEqual([]); // inherited
    expect(codes(reuse("style:test-neutral-base/components/old-label"))).toEqual(["warning REF_DEPRECATED"]);
    expect(codes(reuse("asset:project/other-video/voice"))).toEqual(["error REF_PRIVATE"]);
    expect(codes(reuse("project:other-video/glow-ring"))).toEqual(["error REF_PRIVATE"]);
    // A copy may be adapted before the original is promoted.
    for (const ref of ["project:other-video/glow-ring", "asset:project/other-video/voice"]) {
      expect(codes({ decision: "adapt", ref, output: "scenes/Ring.tsx", promotion: { state: "proposed" } })).toEqual([]);
    }
  });

  it("asks why an obvious match was not used", () => {
    expect(codes({ searched: ["crate"] })).toEqual(["warning REUSE_UNANSWERED"]);
    expect(codes({ searched: ["crate"], considered: [{ ref: "asset:shared/crate", why: "Wrong era" }] })).toEqual([]);
  });

  it("checks that something marked promoted is really in the library", () => {
    const promotion = (ref: string, target: string) => ({ promotion: { state: "promoted", target, styles: ["*"], checks, review, ref } });
    expect(codes(promotion("asset:shared/crate", "shared-asset"))).toEqual([]);
    expect(codes(promotion("asset:shared/barrel", "shared-asset"))).toEqual(["error PROMOTION_MISSING"]);
    expect(codes(promotion("asset:shared/crate", "core"))).toEqual(["error PROMOTION_TARGET"]);
  });

  it("lists what still waits for a promotion decision", () => {
    const plan = ResourcePlanSchema.parse({ needs: [need({ id: "a" }), need({ id: "b", promotion: { state: "proposed" } }), need({ id: "c", promotion: { state: "declined", review } })] });
    expect(undecided(plan).map((n) => n.id)).toEqual(["a", "b"]);
  });
});

describe("asset graph", () => {
  it("finds missing dependencies and approved assets that lean on unapproved ones", () => {
    const wood = asset({ id: "wood", type: "texture" });
    expect(checkAssetGraph([asset({ dependencies: ["wood"] }), wood])).toEqual([]);
    expect(checkAssetGraph([asset({ dependencies: ["wood"] })])).toHaveLength(1);
    const approved = asset({ dependencies: ["wood"], status: "approved", review: { by: "Owner", date: "2026-12-22" }, files: [{ path: "model.glb", role: "main" }, { path: "p.png", role: "preview" }] });
    expect(checkAssetGraph([approved, wood])[0]!.message).toContain("experimental");
  });
});
