/**
 * Neutral, non-artistic Style Pack fixtures used to test and demonstrate the registry.
 * They are NOT Style Packs: gray swatches and placeholder presets only.
 */
import { defineStylePack, type StylePackDefinition } from "../types";

export interface NeutralTokens {
  color: { background: string; surface: string; foreground: string; accent: string };
  spacing: { unit: number };
  label?: string;
}

const lightingPreset = (key: number, fill: number, rim: number) => ({ key, fill, rim });

export const neutralBase100 = defineStylePack({
  manifest: {
    specVersion: 1,
    id: "test-neutral-base",
    displayName: "Test Neutral Base",
    description: "Neutral fixture used by core tests. Not an artistic style.",
    version: "1.0.0",
    status: "experimental",
    engine: ">=0.1.0 <1.0.0",
    requires: { capabilities: ["render.three"] },
    mixableWith: ["*"],
    provides: {
      components: [{ id: "label", status: "implemented" }],
      lighting: [{ id: "key-fill-rim", status: "implemented" }],
      camera: [{ id: "static-wide", status: "experimental" }],
    },
  },
  tokens: {
    color: { background: "#1e1e22", surface: "#2c2c31", foreground: "#e4e4e7", accent: "#8b8b94" },
    spacing: { unit: 8 },
    label: "base 1.0.0",
  } satisfies NeutralTokens,
  resources: {
    components: { label: "label-v1" },
    lighting: { "key-fill-rim": lightingPreset(1, 0.4, 0.2) },
    camera: { "static-wide": { fov: 40, position: [0, 2, 8] } },
  },
});

export const neutralBase110 = defineStylePack({
  ...neutralBase100,
  manifest: {
    ...neutralBase100.manifest,
    version: "1.1.0",
    provides: {
      ...neutralBase100.manifest.provides,
      components: [
        { id: "label", status: "implemented" },
        { id: "old-label", status: "deprecated", replacedBy: "label" },
      ],
    },
  },
  tokens: { ...neutralBase100.tokens, label: "base 1.1.0" },
  resources: {
    ...neutralBase100.resources,
    components: { label: "label-v1.1", "old-label": "old" },
  },
});

export const sharedLib = defineStylePack({
  manifest: {
    specVersion: 1,
    id: "test-shared-lib",
    displayName: "Test Shared Library",
    description: "Neutral shared-resource fixture.",
    version: "1.2.0",
    status: "experimental",
    engine: ">=0.1.0 <1.0.0",
    mixableWith: ["*"],
    provides: {
      transitions: [{ id: "cross-dissolve", status: "validated" }],
      lighting: [{ id: "key-fill-rim", status: "implemented" }],
    },
  },
  resources: {
    transitions: { "cross-dissolve": { durationFrames: 15 } },
    lighting: { "key-fill-rim": lightingPreset(9, 9, 9) },
  },
});

export const neutralVariant = defineStylePack({
  manifest: {
    specVersion: 1,
    id: "test-neutral-variant",
    displayName: "Test Neutral Variant",
    description: "Extends the base fixture and overrides a few resources.",
    version: "1.0.0",
    status: "experimental",
    engine: ">=0.1.0 <1.0.0",
    extends: { id: "test-neutral-base", version: "^1.0.0" },
    dependencies: { "test-shared-lib": "^1.0.0" },
    mixableWith: ["test-neutral-base"],
    provides: {
      lighting: [{ id: "key-fill-rim", status: "implemented" }],
      motion: [{ id: "slow-drift", status: "experimental" }],
    },
  },
  tokens: { color: { accent: "#a9a9c8" }, label: "variant 1.0.0" },
  resources: {
    lighting: { "key-fill-rim": lightingPreset(0.8, 0.5, 0.6) },
    motion: { "slow-drift": { speed: 0.1 } },
  },
});

export const futureEngine = defineStylePack({
  manifest: {
    ...neutralBase100.manifest,
    id: "test-future-engine",
    displayName: "Test Future Engine",
    engine: ">=9.0.0",
  },
  resources: neutralBase100.resources,
});

export const needsMissingCapability = defineStylePack({
  manifest: {
    ...neutralBase100.manifest,
    id: "test-needs-capability",
    displayName: "Test Needs Capability",
    requires: { capabilities: ["render.gpu-raytracing"] },
  },
  resources: neutralBase100.resources,
});

const cycleManifest = (id: string, other: string) => ({
  specVersion: 1,
  id,
  displayName: id,
  description: "Cycle fixture.",
  version: "1.0.0",
  status: "experimental",
  engine: "*",
  dependencies: { [other]: "^1.0.0" },
});
export const cycleA = defineStylePack({ manifest: cycleManifest("test-cycle-a", "test-cycle-b") });
export const cycleB = defineStylePack({ manifest: cycleManifest("test-cycle-b", "test-cycle-a") });

export const brokenManifest: StylePackDefinition = {
  manifest: { specVersion: 1, id: "Test Broken", version: "1.0", status: "final", engine: "*" },
};

export const futureSpec: StylePackDefinition = {
  manifest: { ...neutralBase100.manifest, id: "test-future-spec", specVersion: 2 },
};

/** The fixtures a healthy registry is expected to accept without errors. */
export const healthyFixtures = [neutralBase100, neutralBase110, sharedLib, neutralVariant];
