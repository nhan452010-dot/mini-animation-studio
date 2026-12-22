import type { ResourceStatus } from "../style-registry";

/** Where a resource lives, in the order a project must search (docs/RESOURCE_LIBRARY.md). */
export const LIBRARY_LAYERS = ["core", "style", "asset", "project"] as const;
export type LibraryLayer = (typeof LIBRARY_LAYERS)[number];

/**
 * One searchable resource. `ref` is its stable address, used by project files:
 *   core:animation.spring · style:celestial/environments/grass · asset:shared/orbit-study
 *   asset:project/my-video/narration · project:my-video/counter-ring (made by a project, not promoted)
 */
export interface ResourceCard {
  ref: string;
  layer: LibraryLayer;
  /** Capability area, Style Pack category or asset type. */
  category: string;
  name: string;
  description: string;
  location: string;
  /** One maturity ladder for every layer (core/style-registry). */
  status: ResourceStatus;
  /** Style ids it suits, or "*". */
  styles: string[];
  tags: string[];
  limitations?: string;
  example?: string;
  replacedBy?: string;
}

export const REF_RE = /^(?:core:[a-z]+\.[a-z-]+|style:[a-z][a-z0-9-]*\/[a-z]+\/[a-z0-9][a-z0-9._-]*|asset:(?:shared|style\/[a-z0-9-]+|project\/[a-z0-9-]+)\/[a-z0-9-]+|project:[a-z0-9-]+\/[a-z0-9-]+)$/;
export const layerOf = (ref: string): LibraryLayer => ref.slice(0, ref.indexOf(":")) as LibraryLayer;
