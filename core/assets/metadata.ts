/**
 * Metadata of one reusable asset: `metadata.json` in the asset's own folder, format 2.
 *
 *   assets/shared/<id>/            scope "shared"   any style, any project
 *   styles/<pack>/assets/<id>/     scope "style"    owned by one Style Pack
 *   projects/<project>/assets/<id>/ scope "project" owned by one video project
 *
 * Scope says where an asset may be used, status says how far it is trusted; the two are independent
 * (a shared rock can be experimental, a project's voice track approved). See docs/ASSETS.md.
 */
import semver from "semver";
import { z } from "zod";

export const ASSET_SCHEMA_VERSION = 2;

export const ASSET_TYPES = [
  "model", // static glTF/GLB
  "character", // rigged and animated glTF/GLB
  "animation", // clips only
  "texture",
  "hdri",
  "material",
  "shader",
  "font",
  "audio",
  "video",
  "image",
  "data",
] as const;
export type AssetType = (typeof ASSET_TYPES)[number];

export const ASSET_SCOPES = ["shared", "style", "project"] as const;
export type AssetScope = (typeof ASSET_SCOPES)[number];

/** candidate = technically checked and proposed for approval; approved = the owner accepted it. */
export const ASSET_STATUSES = ["experimental", "candidate", "approved", "deprecated"] as const;
export type AssetStatus = (typeof ASSET_STATUSES)[number];

export const SOURCE_KINDS = ["procedural", "handmade", "ai-generated", "scanned", "recorded", "third-party", "converted"] as const;

/** Roles that stay in the repository; every other role is copied to public/ for the renderer. */
export const UNPUBLISHED_ROLES = ["source", "preview"] as const;
export const FILE_ROLES = ["main", "lod", "texture", "variant", "other", ...UNPUBLISHED_ROLES] as const;

const VISUAL_TYPES: readonly AssetType[] = ["model", "character", "texture", "hdri", "material", "image", "video"];
const MODEL_TYPES: readonly AssetType[] = ["model", "character", "animation"];

const text = z.string().trim().min(1);
export const assetId = z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, "must be kebab-case: a-z, 0-9 and single hyphens");
export const isoDate = z.iso.date();
const version = z.string().refine((v) => semver.valid(v) === v, "must be a full semantic version, e.g. 1.0.0");
/** Relative path inside the asset folder, with forward slashes. */
export const assetPath = z
  .string()
  .regex(/^[A-Za-z0-9_][A-Za-z0-9._-]*(?:\/[A-Za-z0-9_][A-Za-z0-9._-]*)*$/, "must be a relative path inside the asset folder");

const AssetFileSchema = z.strictObject({
  path: assetPath,
  role: z.enum(FILE_ROLES),
  /** Level of detail for role "lod"; 0 is the most detailed. */
  lod: z.number().int().min(0).optional(),
  /** Free tag, e.g. "meshopt" or "take-2". */
  variant: text.optional(),
});
export type AssetFile = z.infer<typeof AssetFileSchema>;

export const assetMetadata = z
  .strictObject({
    schema: z.literal(ASSET_SCHEMA_VERSION),
    id: assetId,
    name: text,
    description: text.optional(),
    type: z.enum(ASSET_TYPES),
    /** Version of the asset itself. */
    version,
    scope: z.enum(ASSET_SCOPES),
    /** Style Pack id (scope "style") or project id (scope "project"). */
    owner: assetId.optional(),
    status: z.enum(ASSET_STATUSES),
    source: z.strictObject({
      kind: z.enum(SOURCE_KINDS),
      creator: text,
      /** Program that made it, e.g. "Blender 5.3.1". */
      tool: text.optional(),
      /** Where it came from: URL, service, model. Required for third-party and AI assets. */
      origin: text.optional(),
      /** Seed, prompt or settings that reproduce it. */
      parameters: z.record(z.string(), z.unknown()).optional(),
      created: isoDate.optional(),
    }),
    rights: z.strictObject({
      /** SPDX id or a short name, e.g. "CC0-1.0", "UNLICENSED" (studio property). */
      license: text,
      commercialUse: z.boolean(),
      /** Credit line that must appear with the video. */
      attribution: text.optional(),
      restrictions: text.optional(),
    }),
    /** Style Packs it suits; ["*"] = style-neutral. */
    compatibleStyles: z.array(z.union([assetId, z.literal("*")])).min(1),
    /** Ids of other assets it needs. */
    dependencies: z.array(assetId).default([]),
    files: z.array(AssetFileSchema).min(1),
    technical: z
      .strictObject({
        units: z.literal("m").optional(),
        up: z.literal("Y").optional(),
        /** Budgets the asset promises to stay under; `npm run library:check` compares maxBytes. */
        maxBytes: z.number().int().positive().optional(),
        triangles: z.number().int().min(0).optional(),
        durationSeconds: z.number().positive().optional(),
        notes: text.optional(),
      })
      .default({}),
    tags: z.array(assetId).default([]),
    review: z
      .strictObject({ by: text, date: isoDate, notes: text.optional() })
      .optional(),
    /** For deprecated assets: id of the replacement. */
    replacedBy: assetId.optional(),
  })
  .superRefine((a, ctx) => {
    const fail = (path: string[], message: string) => ctx.addIssue({ code: "custom", path, message });
    if (a.scope === "shared" ? a.owner !== undefined : a.owner === undefined) {
      fail(["owner"], a.scope === "shared" ? "shared assets have no owner" : `scope "${a.scope}" needs an owner`);
    }
    if ((a.source.kind === "third-party" || a.source.kind === "ai-generated") && !a.source.origin) {
      fail(["source", "origin"], `${a.source.kind} assets must record where they came from`);
    }
    const mains = a.files.filter((f) => f.role === "main");
    if (!mains.length) fail(["files"], 'at least one file needs role "main"');
    // Voice tracks and texture sets have many main files; a model has exactly one.
    if (MODEL_TYPES.includes(a.type)) {
      if (mains.length > 1) fail(["files"], `a ${a.type} has one main file`);
      if (a.technical.units !== "m" || a.technical.up !== "Y") fail(["technical"], "models declare units \"m\" and up \"Y\"");
    }
    if (new Set(a.files.map((f) => f.path)).size !== a.files.length) fail(["files"], "a file is listed twice");
    for (const f of a.files) if (f.role === "lod" && f.lod === undefined) fail(["files"], `${f.path}: role "lod" needs a lod number`);
    if (a.status === "approved") {
      if (!a.review) fail(["review"], "approved assets record who approved them and when");
      if (!a.rights.commercialUse) fail(["rights", "commercialUse"], "approved assets must allow commercial use");
      if (VISUAL_TYPES.includes(a.type) && !a.files.some((f) => f.role === "preview")) fail(["files"], "approved visual assets need a preview image");
    }
  });
export type AssetMetadata = z.output<typeof assetMetadata>;
export type AssetMetadataInput = z.input<typeof assetMetadata>;

export const isPublished = (f: Pick<AssetFile, "role">): boolean => !(UNPUBLISHED_ROLES as readonly string[]).includes(f.role);
export const mainFile = (a: Pick<AssetMetadata, "files">): string => a.files.find((f) => f.role === "main")!.path;
export const suitsStyle = (a: Pick<AssetMetadata, "compatibleStyles">, styleId: string): boolean =>
  a.compatibleStyles.includes("*") || a.compatibleStyles.includes(styleId);

/** Folder of an asset inside public/, also the path given to staticFile(). */
export function publicAssetDir(scope: AssetScope, owner: string | undefined, id: string): string {
  assetId.parse(id);
  if (scope === "shared") return `assets/shared/${id}`;
  return `${scope === "style" ? "styles" : "projects"}/${assetId.parse(owner)}/${id}`;
}
