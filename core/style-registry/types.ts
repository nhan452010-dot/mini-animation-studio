import type { ResourceCategory, StylePackManifest } from "./manifest-schema";

/** Runtime implementations of a pack's resources, keyed by category and then by resource id. */
export type StylePackResources = { [K in ResourceCategory]?: Readonly<Record<string, unknown>> };

/**
 * What a Style Pack module exports (normally `styles/<id>/index.ts`).
 *
 * `manifest` is the raw content of style.json; it is validated when the pack is registered, so
 * a broken manifest is reported by the registry instead of crashing the whole studio at import time.
 */
export interface StylePackDefinition<TTokens = unknown> {
  manifest: unknown;
  tokens?: TTokens;
  resources?: StylePackResources;
  /** Repository-relative pack directory (e.g. "styles/celestial"), used by Node-side file checks. */
  root?: string;
}

/** Identity helper that keeps the literal types of a Style Pack definition. */
export const defineStylePack = <T extends StylePackDefinition>(definition: T): T => definition;

export type PackKey = `${string}@${string}`;

export interface InstalledStylePack<TTokens = unknown> {
  key: PackKey;
  manifest: StylePackManifest;
  tokens: TTokens | undefined;
  resources: StylePackResources;
  root?: string;
  /** False when the pack was registered from its manifest only (e.g. by Node tooling). */
  hasRuntime: boolean;
}

export type IssueLevel = "error" | "warning";

export type IssueCode =
  | "MANIFEST_INVALID"
  | "SPEC_UNSUPPORTED"
  | "DUPLICATE_VERSION"
  | "ENGINE_INCOMPATIBLE"
  | "CAPABILITY_MISSING"
  | "EXTENDS_MISSING"
  | "DEPENDENCY_MISSING"
  | "DEPENDENCY_CYCLE"
  | "RESOURCE_NOT_IMPLEMENTED"
  | "RESOURCE_UNDECLARED"
  | "RESOURCE_DEPRECATED"
  | "RESOURCE_NOT_FOUND"
  | "PACK_DEPRECATED"
  | "STYLE_NOT_INSTALLED"
  | "VERSION_NOT_SATISFIED"
  | "VERSION_NOT_LOCKED"
  | "SELECTION_INVALID"
  | "STYLE_NOT_MIXABLE"
  | "SCENE_STYLE_NOT_DECLARED"
  | "FILE_MISSING"
  | "DIRECTORY_MISMATCH";

export interface StyleIssue {
  level: IssueLevel;
  code: IssueCode;
  message: string;
  /** Pack the issue belongs to, as id@version (or bare id when the version is unknown). */
  pack?: string;
  /** Location inside the manifest, e.g. "provides.components[2].id". */
  path?: string;
}

export class StyleRegistryError extends Error {
  readonly code: IssueCode;
  readonly issues: StyleIssue[];
  constructor(code: IssueCode, message: string, issues: StyleIssue[] = []) {
    super(message);
    this.name = "StyleRegistryError";
    this.code = code;
    this.issues = issues;
  }
}

export interface ResolvedResource<T = unknown> {
  value: T;
  category: ResourceCategory;
  id: string;
  /** Pack that supplied the value. */
  from: PackKey;
  /** Packs searched, in order, until the value was found. */
  searched: PackKey[];
  status: StylePackManifest["provides"][ResourceCategory][number]["status"] | "undeclared";
  warnings: StyleIssue[];
}

export interface PackReport {
  pack: PackKey;
  ok: boolean;
  issues: StyleIssue[];
  /** The pack and everything it extends or depends on, dependencies first. */
  loadOrder: PackKey[];
}

export interface ResolvedSelection {
  primary: InstalledStylePack;
  secondary: InstalledStylePack[];
  /** True when the project pins an exact primary version. */
  locked: boolean;
  issues: StyleIssue[];
}
