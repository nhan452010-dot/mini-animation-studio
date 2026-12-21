import type React from "react";
import { RegistryDemo } from "../style-registry/demo/RegistryDemo";
import { TestCard, type TestCardProps } from "./components/TestCard";
import { WebGLDiagnostics } from "./components/WebGLDiagnostics";
import { FORMATS } from "./formats";

/**
 * Shape every module uses to hand compositions to src/Root.tsx.
 * Ids may contain letters, digits and '-' only; prefix them by layer: Core-, Style-<Id>-, Project-<id>-.
 */
export interface CompositionDef<Props extends Record<string, unknown> = Record<string, unknown>> {
  id: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  component: React.ComponentType<any>;
  durationInFrames: number;
  fps: number;
  width: number;
  height: number;
  defaultProps?: Props;
}

const canvas = FORMATS["vertical-9x16"];

/** Core (Layer A) technical compositions. Neutral by design; no Style Pack involved. */
export const coreRenderCompositions: CompositionDef[] = [
  {
    id: "Core-Render-TestCard",
    component: TestCard,
    durationInFrames: 150,
    fps: canvas.fps,
    width: canvas.width,
    height: canvas.height,
    defaultProps: { label: "Core test card", instances: 4000, shadows: true, showSafeAreas: true } satisfies TestCardProps,
  },
  {
    // Same card without the 3D load; isolates 2D/encode cost in benchmarks.
    id: "Core-Render-TestCardLight",
    component: TestCard,
    durationInFrames: 150,
    fps: canvas.fps,
    width: canvas.width,
    height: canvas.height,
    defaultProps: { label: "Core test card (light)", instances: 0, shadows: false, showSafeAreas: true } satisfies TestCardProps,
  },
  {
    id: "Core-Render-WebGLDiagnostics",
    component: WebGLDiagnostics,
    durationInFrames: 1,
    fps: 30,
    width: 720,
    height: 1280,
  },
  {
    id: "Core-StyleRegistry-Demo",
    component: RegistryDemo,
    durationInFrames: 90,
    fps: canvas.fps,
    width: canvas.width,
    height: canvas.height,
  },
];

const ID_RE = /^[A-Za-z0-9-]+$/;
/** Throws on invalid or duplicate ids so a bad registration fails loudly in the Studio. */
export function assertCompositionIds(defs: CompositionDef[]): void {
  const seen = new Set<string>();
  for (const d of defs) {
    if (!ID_RE.test(d.id)) throw new Error(`Composition id "${d.id}" may contain letters, digits and '-' only.`);
    if (seen.has(d.id)) throw new Error(`Composition id "${d.id}" is registered twice.`);
    seen.add(d.id);
  }
}
