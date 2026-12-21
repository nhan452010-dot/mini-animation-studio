/**
 * Asset metadata schema and classification for the studio's reusable assets.
 *
 * Two independent axes classify every asset:
 *  - scope:  where it may be used  -> shared | style | project
 *  - status: how far it is trusted -> experimental | candidate | approved | deprecated
 * (e.g. a shared experimental rock, a CELESTIAL-scoped approved character).
 *
 * Each asset lives in its own folder with an `asset.json` manifest:
 *   assets/shared/<id>/asset.json         scope "shared"
 *   styles/<pack>/assets/<id>/asset.json  scope "style"
 *   projects/<project>/assets/<id>/asset.json scope "project"
 */

export const ASSET_TYPES = [
  'model', // static mesh(es), glTF/GLB
  'character', // rigged + animated glTF/GLB
  'animation', // animation clips only
  'texture',
  'hdri',
  'material',
  'shader',
  'font',
  'audio',
  'video',
  'image',
  'data',
] as const;
export type AssetType = (typeof ASSET_TYPES)[number];

export const ASSET_SCOPES = ['shared', 'style', 'project'] as const;
export type AssetScope = (typeof ASSET_SCOPES)[number];

export const ASSET_STATUSES = ['experimental', 'candidate', 'approved', 'deprecated'] as const;
export type AssetStatus = (typeof ASSET_STATUSES)[number];

export const SOURCE_KINDS = ['procedural', 'handmade', 'ai-generated', 'scanned', 'third-party', 'converted'] as const;
export type SourceKind = (typeof SOURCE_KINDS)[number];

export interface AssetSource {
  kind: SourceKind;
  /** Generator script / tool / vendor, e.g. "core/assets/blender/make_rock.py". */
  tool?: string;
  toolVersion?: string;
  /** Seed or parameters that reproduce a procedural asset. */
  parameters?: Record<string, unknown>;
  /** For third-party or AI assets: where it came from (URL, service, model). */
  origin?: string;
  author?: string;
  createdAt?: string; // ISO date
}

export interface UsageRights {
  /** SPDX id or a short license name, e.g. "CC0-1.0", "proprietary-studio", "CC-BY-4.0". */
  license: string;
  commercialUse: boolean;
  attributionRequired: boolean;
  attribution?: string;
  /** Free-text restrictions (platforms, territories, expiry). */
  restrictions?: string;
}

export interface AssetFile {
  /** Path relative to the asset folder. */
  path: string;
  /** Role of the file within the asset. */
  role: 'main' | 'lod' | 'texture' | 'preview' | 'source' | 'variant' | 'other';
  /** LOD level for role 'lod' (0 = full detail). */
  lod?: number;
  /** Declared size in bytes (validated against the file). */
  bytes?: number;
  /** Optional free-form tag, e.g. "meshopt+ktx2". */
  variant?: string;
}

export interface TechnicalSpec {
  format?: string; // e.g. "glb", "ktx2", "png"
  /** Upper bounds the validator checks against the real file. */
  maxTriangles?: number;
  maxBytes?: number;
  maxTextureSize?: number;
  /** Measured values (filled by the validator / optimizer). */
  triangles?: number;
  vertices?: number;
  textures?: number;
  materials?: number;
  animations?: string[];
  bones?: number;
  /** World-space size of the bounding box (meters). */
  boundingBox?: [number, number, number];
  /** Units / up axis / forward conventions. */
  units?: 'meters';
  upAxis?: 'Y';
  /** Extensions used, e.g. EXT_meshopt_compression, KHR_texture_basisu. */
  extensions?: string[];
}

export interface AssetMetadata {
  /** Schema version of this manifest format. */
  schema: 1;
  /** Unique id, kebab-case: "neutral-rock". Unique within its scope folder. */
  id: string;
  name: string;
  description?: string;
  type: AssetType;
  /** Semantic version of the asset itself. */
  version: string;
  scope: AssetScope;
  /** For scope "style": the owning Style Pack id. For "project": the project id. */
  owner?: string;
  status: AssetStatus;
  source: AssetSource;
  rights: UsageRights;
  /**
   * Style Packs this asset is suitable for. ["*"] = style-neutral (works anywhere).
   * Style-scoped assets normally list their own pack.
   */
  compatibleStyles: string[];
  /** Ids (optionally "id@range") of other assets this one needs. */
  dependencies?: string[];
  files: AssetFile[];
  technical?: TechnicalSpec;
  /** Preview image relative path (required for visual assets). */
  preview?: string;
  tags?: string[];
  /** Review trail: who approved / deprecated it and why. */
  review?: { by?: string; date?: string; notes?: string; replacedBy?: string };
}

export interface MetadataIssue {
  level: 'error' | 'warning';
  field: string;
  message: string;
}

const ID_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/;
const VISUAL: readonly AssetType[] = ['model', 'character', 'texture', 'hdri', 'material', 'image', 'video'];

/** Structural validation of a manifest (no filesystem access). */
export const validateMetadata = (m: unknown): MetadataIssue[] => {
  const issues: MetadataIssue[] = [];
  const err = (field: string, message: string) => issues.push({ level: 'error', field, message });
  const warn = (field: string, message: string) => issues.push({ level: 'warning', field, message });
  if (typeof m !== 'object' || m === null) {
    err('', 'manifest must be an object');
    return issues;
  }
  const a = m as Partial<AssetMetadata>;
  if (a.schema !== 1) err('schema', 'schema must be 1');
  if (typeof a.id !== 'string' || !ID_RE.test(a.id)) err('id', 'id must be kebab-case [a-z0-9-]');
  if (typeof a.name !== 'string' || !a.name.trim()) err('name', 'name is required');
  if (!ASSET_TYPES.includes(a.type as AssetType)) err('type', `type must be one of ${ASSET_TYPES.join(', ')}`);
  if (typeof a.version !== 'string' || !SEMVER_RE.test(a.version)) err('version', 'version must be semver (e.g. 1.0.0)');
  if (!ASSET_SCOPES.includes(a.scope as AssetScope)) err('scope', `scope must be one of ${ASSET_SCOPES.join(', ')}`);
  if ((a.scope === 'style' || a.scope === 'project') && !a.owner) err('owner', `scope "${a.scope}" requires owner`);
  if (!ASSET_STATUSES.includes(a.status as AssetStatus)) err('status', `status must be one of ${ASSET_STATUSES.join(', ')}`);
  if (!a.source || !SOURCE_KINDS.includes(a.source.kind)) err('source.kind', `source.kind must be one of ${SOURCE_KINDS.join(', ')}`);
  if ((a.source?.kind === 'third-party' || a.source?.kind === 'ai-generated') && !a.source.origin) {
    err('source.origin', `${a.source.kind} assets must record their origin (provenance)`);
  }
  if (!a.rights || typeof a.rights.license !== 'string' || !a.rights.license) err('rights.license', 'license is required');
  else {
    if (typeof a.rights.commercialUse !== 'boolean') err('rights.commercialUse', 'must be boolean');
    if (typeof a.rights.attributionRequired !== 'boolean') err('rights.attributionRequired', 'must be boolean');
    if (a.rights.attributionRequired && !a.rights.attribution) err('rights.attribution', 'attribution text required');
    if (a.status === 'approved' && a.rights.commercialUse === false) warn('rights.commercialUse', 'approved asset cannot be used commercially');
  }
  if (!Array.isArray(a.compatibleStyles) || a.compatibleStyles.length === 0) err('compatibleStyles', 'list at least one style id or "*"');
  else if (a.scope === 'style' && a.owner && !a.compatibleStyles.includes(a.owner) && !a.compatibleStyles.includes('*')) {
    warn('compatibleStyles', `style-scoped asset does not list its owner "${a.owner}"`);
  }
  if (!Array.isArray(a.files) || a.files.length === 0) err('files', 'at least one file is required');
  else {
    if (!a.files.some((f) => f.role === 'main')) err('files', 'one file must have role "main"');
    const seen = new Set<string>();
    for (const f of a.files) {
      if (!f.path || f.path.startsWith('/') || f.path.includes('..')) err('files.path', `invalid relative path "${f.path}"`);
      if (seen.has(f.path)) err('files.path', `duplicate file "${f.path}"`);
      seen.add(f.path);
      if (f.role === 'lod' && (f.lod === undefined || f.lod < 0)) err('files.lod', `LOD file "${f.path}" needs lod >= 0`);
    }
  }
  if (VISUAL.includes(a.type as AssetType) && !a.preview) {
    (a.status === 'approved' ? err : warn)('preview', 'visual assets need a preview image');
  }
  if (a.status === 'deprecated' && !a.review?.notes && !a.review?.replacedBy) warn('review', 'deprecated assets should say why or what replaces them');
  if (a.status === 'approved' && !a.review?.by) err('review.by', 'approved assets must record who approved them');
  for (const d of a.dependencies ?? []) {
    const [id] = d.split('@');
    if (!ID_RE.test(id)) err('dependencies', `invalid dependency id "${d}"`);
  }
  return issues;
};

export const isUsableInProduction = (m: AssetMetadata): boolean => m.status === 'approved';

/** True if the asset may be used by a given Style Pack (respects scope ownership). */
export const isCompatibleWithStyle = (m: AssetMetadata, styleId: string): boolean => {
  if (m.scope === 'style' && m.owner !== styleId && !m.compatibleStyles.includes(styleId)) return false;
  return m.compatibleStyles.includes('*') || m.compatibleStyles.includes(styleId);
};
