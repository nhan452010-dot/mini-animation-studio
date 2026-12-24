import semver from "semver";
import { z } from "zod";
import { SoundIdentitySchema } from "../audio/schema";

/**
 * Style Pack manifest (`styles/<id>/style.json`), specification version 1.
 *
 * The manifest is data only: it describes what a Style Pack is and what it provides.
 * The runtime implementations (React components, material factories, presets) are attached
 * separately with `defineStylePack()` (see ./types.ts). Full prose spec: docs/STYLE_PACK_SPEC.md.
 */
export const STYLE_PACK_SPEC_VERSION = 1;

/** Resource categories a Style Pack can provide. Order is the documentation order. */
export const RESOURCE_CATEGORIES = [
  "assets",
  "components",
  "shaders",
  "materials",
  "environments",
  "characters",
  "lighting",
  "camera",
  "motion",
  "transitions",
  "typography",
  "audio",
  "scenes",
] as const;
export type ResourceCategory = (typeof RESOURCE_CATEGORIES)[number];

/**
 * Maturity of a single resource. Mirrors the studio's maturity ladder:
 * research → experimental → implemented → validated → production → approved; deprecated at any time.
 * "approved" means artistically approved by the project owner.
 */
export const RESOURCE_STATUSES = [
  "research",
  "experimental",
  "implemented",
  "validated",
  "production",
  "approved",
  "deprecated",
] as const;
export type ResourceStatus = (typeof RESOURCE_STATUSES)[number];

/** Lifecycle of the whole Style Pack. */
export const PACK_STATUSES = ["draft", "experimental", "approved", "deprecated"] as const;
export type PackStatus = (typeof PACK_STATUSES)[number];

const STYLE_ID_RE = /^[a-z][a-z0-9-]{1,39}$/;
const RESOURCE_ID_RE = /^[a-z0-9][a-z0-9._-]{0,63}$/;
const CAPABILITY_RE = /^[a-z][a-z0-9-]*(\.[a-z0-9-]+)+$/;
const COMPOSITION_ID_RE = /^[A-Za-z0-9-]+$/;

export const StyleIdSchema = z
  .string()
  .regex(STYLE_ID_RE, "style id must be kebab-case, start with a letter, 2-40 chars");
export const ResourceIdSchema = z
  .string()
  .regex(RESOURCE_ID_RE, "resource id must be lower-case letters, digits, '.', '_' or '-'");
export const CapabilityIdSchema = z
  .string()
  .regex(CAPABILITY_RE, "capability id must be dotted lower-case, e.g. render.three");
export const SemverSchema = z
  .string()
  .refine((v) => semver.valid(v) === v, "must be a full semantic version, e.g. 1.0.0");
export const SemverRangeSchema = z
  .string()
  .refine((v) => semver.validRange(v) !== null, "must be a semver range, e.g. ^1.0.0");

/** A path relative to the Style Pack root. No absolute paths, no escaping the pack. */
export const PackPathSchema = z
  .string()
  .min(1)
  .refine(
    (p) => !p.startsWith("/") && !/^[A-Za-z]:/.test(p) && !p.split(/[\\/]/).includes(".."),
    "must be a relative path inside the Style Pack",
  );

export const ResourceEntrySchema = z
  .object({
    id: ResourceIdSchema,
    status: z.enum(RESOURCE_STATUSES).default("experimental"),
    description: z.string().optional(),
    /** Source file or data file, relative to the pack root. */
    file: PackPathSchema.optional(),
    /** Pack version in which this resource first appeared. */
    since: SemverSchema.optional(),
    /** For deprecated resources: id of the replacement in the same category. */
    replacedBy: ResourceIdSchema.optional(),
    tags: z.array(z.string()).optional(),
  })
  .strict();
export type ResourceEntry = z.output<typeof ResourceEntrySchema>;

const providesShape = Object.fromEntries(
  RESOURCE_CATEGORIES.map((c) => [c, z.array(ResourceEntrySchema).default([])]),
) as { [K in ResourceCategory]: z.ZodDefault<z.ZodArray<typeof ResourceEntrySchema>> };

export const StylePackManifestSchema = z
  .object({
    $schema: z.string().optional(),
    specVersion: z.literal(STYLE_PACK_SPEC_VERSION),
    id: StyleIdSchema,
    displayName: z.string().min(1),
    description: z.string().min(1),
    version: SemverSchema,
    status: z.enum(PACK_STATUSES),
    /** Core Engine versions this pack works with (see core/version.ts). */
    engine: SemverRangeSchema,
    requires: z
      .object({ capabilities: z.array(CapabilityIdSchema).default([]) })
      .strict()
      .prefault({}),
    /** Inherit every resource of another pack; this pack's own resources override by id. */
    extends: z.object({ id: StyleIdSchema, version: SemverRangeSchema }).strict().optional(),
    /** Other packs (typically shared libraries) whose resources this pack may fall back to. */
    dependencies: z.record(StyleIdSchema, SemverRangeSchema).default({}),
    /** Styles this pack may be combined with in one video ("*" = any). Checked both ways. */
    mixableWith: z.array(z.union([StyleIdSchema, z.literal("*")])).default([]),
    /** Design tokens file (JSON), relative to the pack root. */
    tokens: PackPathSchema.optional(),
    /** Artistic documentation: free keys such as artBible, characterBible, visualQa. */
    docs: z.record(z.string(), PackPathSchema).default({}),
    /** Sound identity: levels, ducking, loudness and named sounds. Inherited through `extends` as a whole. */
    sound: SoundIdentitySchema.optional(),
    provides: z.object(providesShape).strict().prefault({}),
    qa: z
      .object({
        /** Visual QA rubric document, relative to the pack root. */
        visualQa: PackPathSchema.optional(),
        /** Minimum artistic QA score (0-100) required for approval. */
        minimumScore: z.number().min(0).max(100).optional(),
        /** Technical QA thresholds that override the core defaults, keyed by check id. */
        thresholds: z.record(z.string(), z.number()).default({}),
      })
      .strict()
      .prefault({}),
    demos: z
      .array(
        z
          .object({
            compositionId: z.string().regex(COMPOSITION_ID_RE, "letters, digits and '-' only"),
            description: z.string().optional(),
          })
          .strict(),
      )
      .default([]),
    provenance: z
      .object({ origin: z.string().min(1), license: z.string().min(1), notes: z.string().optional() })
      .strict()
      .optional(),
    changelog: PackPathSchema.optional(),
  })
  .strict();

/** Manifest after parsing: every optional collection is filled with its default. */
export type StylePackManifest = z.output<typeof StylePackManifestSchema>;
/** Manifest as written in style.json. */
export type StylePackManifestInput = z.input<typeof StylePackManifestSchema>;

/**
 * Project-level style selection (Layer C), e.g. from a video project's project.json:
 * `{ "primaryStyle": "celestial", "styleVersion": "1.0.0", "secondaryStyles": [] }`.
 * An exact `styleVersion` locks the project to that version; a range is accepted with a warning.
 */
const SecondaryStyleSchema = z.union([
  z.object({ id: StyleIdSchema, version: SemverRangeSchema }).strict(),
  z
    .string()
    .regex(/^[a-z][a-z0-9-]{1,39}@.+$/, "use 'id@version' or { id, version }")
    .transform((s) => {
      const at = s.indexOf("@");
      return { id: s.slice(0, at), version: s.slice(at + 1) };
    })
    .pipe(z.object({ id: StyleIdSchema, version: SemverRangeSchema })),
]);

export const StyleSelectionSchema = z.object({
  primaryStyle: StyleIdSchema,
  styleVersion: SemverRangeSchema,
  secondaryStyles: z.array(SecondaryStyleSchema).default([]),
});
export type StyleSelection = z.output<typeof StyleSelectionSchema>;
export type StyleSelectionInput = z.input<typeof StyleSelectionSchema>;
