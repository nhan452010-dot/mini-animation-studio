/**
 * Data files of a video project (Layer C), `projects/<id>/`. The process that fills them is
 * docs/PRODUCTION_WORKFLOW.md; resources.json is defined in core/library/plan.ts.
 *
 *   project.json     canvas, length, style selection     brief.json      what the owner asked for
 *   script.json      research, sources, narration lines  storyboard.json scenes, timing, intent
 *   resources.json   reuse, adapt or create              reviews.json    approvals and artistic reviews
 *   renders.json     written by `npm run project:render`
 */
import { z } from "zod";
import { assetId, isoDate } from "../assets/metadata";
import { THRESHOLD_KEYS } from "../qa/config";
import { FORMATS, SUPPORTED_FPS } from "../render/formats";
import { QUALITY_PRESET_IDS, type QualityPresetId } from "../render/presets";
import { StyleSelectionSchema } from "../style-registry";

export const PROJECT_SPEC_VERSION = 1;

const text = z.string().trim().min(1);
/** Shorter than other ids because it becomes part of composition ids and file names. */
export const projectId = assetId.max(48);
const even = z.number().int().min(16).refine((v) => v % 2 === 0, "must be even (H.264 needs even dimensions)");
const px = z.number().int().min(0);
const canvas = FORMATS["vertical-9x16"];

const uniqueIds = (items: readonly { id: string }[], ctx: z.RefinementCtx, path: string) => {
  const seen = new Set<string>();
  items.forEach((item, i) => {
    if (seen.has(item.id)) ctx.addIssue({ code: "custom", path: [path, i, "id"], message: `duplicate id "${item.id}"` });
    seen.add(item.id);
  });
};

// ---------------------------------------------------------------- project.json

export const VideoProjectSchema = z
  .strictObject({
    specVersion: z.literal(PROJECT_SPEC_VERSION).default(PROJECT_SPEC_VERSION),
    projectId,
    title: text.optional(),
    /**
     * "production": a real video; owner approvals and the artistic minimum score apply.
     * "test": proves the pipeline with neutral fixtures and never counts as artwork.
     */
    purpose: z.enum(["production", "test"]).default("production"),
    status: z.enum(["active", "paused", "delivered", "archived"]).default("active"),
    ...StyleSelectionSchema.shape,
    /** BCP 47 tag of narration and on-screen text. */
    language: z.string().regex(/^[a-z]{2,3}(-[A-Za-z0-9]+)*$/).default("vi"),
    /** Target length. The real length comes from the storyboard and the narration. */
    durationSeconds: z.number().positive().max(3600),
    width: even.default(canvas.width),
    height: even.default(canvas.height),
    fps: z.number().refine((v) => (SUPPORTED_FPS as readonly number[]).includes(v), `must be one of ${SUPPORTED_FPS.join(", ")}`).default(canvas.fps),
    /** Pixels kept free of text at each edge. Default: 10 % of each dimension. */
    safeArea: z.strictObject({ top: px, right: px, bottom: px, left: px }).optional(),
    qa: z
      .strictObject({
        /** Technical QA thresholds, over those of the Style Pack (docs/QA.md). */
        thresholds: z.record(z.string().refine((k) => THRESHOLD_KEYS.includes(k), "is not a QA threshold (core/qa/config.ts)"), z.number()).default({}),
      })
      .prefault({}),
    delivery: z.strictObject({ date: isoDate, location: text }).optional(),
  })
  .superRefine((p, ctx) => {
    if (p.status === "delivered" && !p.delivery) ctx.addIssue({ code: "custom", path: ["delivery"], message: "a delivered project records the date and where the final file is" });
    const s = p.safeArea;
    if (s && (s.left + s.right >= p.width || s.top + s.bottom >= p.height)) ctx.addIssue({ code: "custom", path: ["safeArea"], message: "leaves no room for content" });
  });
export type VideoProject = z.output<typeof VideoProjectSchema>;
export type VideoProjectInput = z.input<typeof VideoProjectSchema>;

// ---------------------------------------------------------------- brief.json

export const BriefSchema = z.strictObject({
  /** The owner's own words, unedited. Everything else in the brief is an interpretation of them. */
  request: text,
  topic: text,
  audience: text,
  /** What the viewer should know, feel or do at the end. */
  objective: text,
  keyMessages: z.array(text).min(1),
  tone: text,
  mustInclude: z.array(text).default([]),
  mustAvoid: z.array(text).default([]),
  /** "voice" = narrated; "none" = text and pictures only. */
  narration: z.enum(["voice", "none"]),
  music: z.enum(["yes", "none"]).default("none"),
  /** Decisions taken without asking; the owner reads these at the storyboard approval. */
  assumptions: z.array(text).default([]),
});
export type Brief = z.output<typeof BriefSchema>;

// ---------------------------------------------------------------- script.json

export const ScriptSchema = z
  .strictObject({
    research: z.strictObject({ status: z.enum(["open", "done", "not-needed"]), notes: text.optional() }),
    sources: z
      .array(z.strictObject({ id: assetId, title: text, url: z.url().optional(), accessed: isoDate.optional(), /** What this source confirms. */ supports: text }))
      .default([]),
    /** Compound words and names that must not be split across lines (core/typography has no dictionary). */
    keepTogether: z.array(text).default([]),
    lines: z
      .array(
        z.strictObject({
          id: assetId,
          /** Narration, or on-screen text when there is no voice. May use \ce{…} and \m{…}. */
          text,
          /** A "fact" can be wrong and needs a source; "story" is everything else. */
          kind: z.enum(["fact", "story"]),
          sources: z.array(assetId).default([]),
        }),
      )
      .min(1),
  })
  .superRefine((s, ctx) => {
    uniqueIds(s.lines, ctx, "lines");
    uniqueIds(s.sources, ctx, "sources");
    if (s.research.status === "not-needed" && !s.research.notes) ctx.addIssue({ code: "custom", path: ["research", "notes"], message: "say why no research is needed" });
    const known = new Set(s.sources.map((x) => x.id));
    s.lines.forEach((l, i) => {
      for (const id of l.sources) if (!known.has(id)) ctx.addIssue({ code: "custom", path: ["lines", i, "sources"], message: `unknown source "${id}"` });
    });
  });
export type Script = z.output<typeof ScriptSchema>;
export type ScriptLine = Script["lines"][number];

// ---------------------------------------------------------------- storyboard.json

const seconds = z.number().min(0);
/** true = the whole scene; otherwise ranges in seconds from the start of the scene. */
const Intent = z.union([z.literal(true), z.array(z.tuple([seconds, seconds]).refine(([a, b]) => b > a, "range end before start"))]);

export const StoryboardSchema = z
  .strictObject({
    scenes: z
      .array(
        z.strictObject({
          id: assetId,
          title: text,
          /** Why the scene exists: what the viewer understands or feels after it. */
          purpose: text,
          visual: text,
          camera: text.optional(),
          motion: text.optional(),
          sound: text.optional(),
          onScreenText: z.array(text).default([]),
          /** Script lines spoken (or shown) in this scene, in order. */
          lines: z.array(assetId).default([]),
          timing: z
            .strictObject({
              /** Fixed length. Without it the scene is as long as its lines, plus the pauses below. */
              seconds: z.number().positive().optional(),
              /** Before the first line, between lines and after the last line. */
              leadIn: seconds.default(0.4),
              gap: seconds.default(0.25),
              tail: seconds.default(0.6),
            })
            .prefault({}),
          /** How the scene enters. It overlaps the end of the previous scene by `seconds`. */
          transition: z
            .strictObject({
              /** cut · dissolve (drawn by the engine) · scene (the scene draws its own entrance). */
              type: z.enum(["cut", "dissolve", "scene"]),
              seconds: seconds.default(0),
            })
            .refine((t) => (t.type === "cut") === (t.seconds === 0), "a cut has no duration; other transitions need one")
            .prefault({ type: "cut" }),
          /** Secondary style of the project for this scene. */
          style: assetId.optional(),
          /** Choices technical QA must not report as defects. */
          intentional: z.strictObject({ static: Intent, black: Intent, flicker: Intent, silence: Intent }).partial().default({}),
        }),
      )
      .min(1),
  })
  .superRefine((s, ctx) => {
    uniqueIds(s.scenes, ctx, "scenes");
    const used = new Map<string, string>();
    s.scenes.forEach((scene, i) => {
      if (!scene.lines.length && scene.timing.seconds === undefined) ctx.addIssue({ code: "custom", path: ["scenes", i, "timing"], message: "a scene without lines needs timing.seconds" });
      if (i === 0 && scene.transition.type !== "cut") ctx.addIssue({ code: "custom", path: ["scenes", i, "transition"], message: "the first scene has nothing to overlap" });
      for (const l of scene.lines) {
        if (used.has(l)) ctx.addIssue({ code: "custom", path: ["scenes", i, "lines"], message: `line "${l}" is already used in scene "${used.get(l)}"` });
        used.set(l, scene.id);
      }
    });
  });
export type Storyboard = z.output<typeof StoryboardSchema>;
export type StoryboardInput = z.input<typeof StoryboardSchema>;
export type StoryboardScene = Storyboard["scenes"][number];

// ---------------------------------------------------------------- reviews.json

/** Points where the owner decides. The storyboard is cheap to change, the final render is not. */
export const GATES = ["storyboard", "preview"] as const;
export type Gate = (typeof GATES)[number];

export const ReviewsSchema = z.strictObject({
  approvals: z
    .array(
      z.strictObject({
        gate: z.enum(GATES),
        by: text,
        date: isoDate,
        /** The owner's own words. An agent never writes an approval on its own judgement. */
        quote: text,
        link: z.url().optional(),
        /** Fingerprint of what was approved; a later change makes the approval outdated. */
        digest: text,
        /** Preview only: engine, style and shared assets at that time. A change there is a warning. */
        shared: text.optional(),
      }),
    )
    .default([]),
  reviews: z
    .array(
      z
        .strictObject({
          id: assetId,
          /** Id of the render that was watched (renders.json). */
          render: text,
          by: text,
          date: isoDate,
          /** Rubric of the Style Pack; the maximums add up to 100. */
          scores: z.array(z.strictObject({ category: text, max: z.number().positive(), score: z.number().min(0), note: text })).min(1),
          /** Reasons to reject whatever the score (AGENTS.md, Visual QA). */
          criticalFailures: z.array(text).default([]),
          /** Frames or files that were looked at. */
          evidence: z.array(text).min(1),
          issues: z
            .array(
              z
                .strictObject({ id: assetId, scene: assetId.optional(), note: text, status: z.enum(["open", "fixed", "accepted"]), resolution: text.optional() })
                .refine((i) => i.status === "open" || i.resolution, "a closed issue says how it was resolved"),
            )
            .default([]),
        })
        .superRefine((r, ctx) => {
          const total = r.scores.reduce((s, x) => s + x.max, 0);
          if (Math.abs(total - 100) > 1e-6) ctx.addIssue({ code: "custom", path: ["scores"], message: `maximums add up to ${total}, not 100` });
          r.scores.forEach((s, i) => {
            if (s.score > s.max) ctx.addIssue({ code: "custom", path: ["scores", i], message: `${s.score} is above the maximum of ${s.max}` });
          });
        }),
    )
    .default([]),
});
export type Reviews = z.output<typeof ReviewsSchema>;
export type ArtisticReview = Reviews["reviews"][number];
export const reviewTotal = (r: Pick<ArtisticReview, "scores">): number => Math.round(r.scores.reduce((s, x) => s + x.score, 0) * 10) / 10;

// ---------------------------------------------------------------- renders.json

export const RenderRecordSchema = z.strictObject({
  id: text,
  quality: z.enum(QUALITY_PRESET_IDS as [QualityPresetId, ...QualityPresetId[]]),
  composition: text,
  createdAt: z.iso.datetime(),
  /** Fingerprint of the project's files at render time. */
  inputs: text,
  /** Fingerprint of the engine and style code and the shared assets it used. Without it a render counts as outdated. */
  shared: text.optional(),
  /** Commit and whether other files were changed on top of it: what to check out to render it again. */
  git: z.strictObject({ commit: text, dirty: z.boolean() }).nullable(),
  engine: text,
  styles: z.array(text),
  narration: z.enum(["none", "estimated", "measured", "mixed"]),
  file: z.strictObject({
    /** Not in git (out/ is ignored). The hash is of the file as rendered. */
    path: text,
    sha256: z.string().regex(/^[0-9a-f]{64}$/),
    bytes: z.number().int().positive(),
    width: z.number().int(),
    height: z.number().int(),
    fps: z.number(),
    frames: z.number().int(),
    audio: z.boolean(),
  }),
  /** Time to render the pictures that were not there yet. */
  renderSeconds: z.number(),
  /** Pictures taken over from earlier renders because nothing they depend on had changed. */
  reusedFrames: z.number().int().min(0).optional(),
  qa: z.strictObject({ status: z.enum(["pass", "warn", "fail"]), report: text, errors: z.array(text), warnings: z.array(text) }),
});
export type RenderRecord = z.output<typeof RenderRecordSchema>;
export const RendersSchema = z.strictObject({ renders: z.array(RenderRecordSchema).default([]) });
export type Renders = z.output<typeof RendersSchema>;

// ---------------------------------------------------------------- issues

/** error = wrong or contradictory; warning = look at it; todo = not finished yet. */
export type WorkflowLevel = "error" | "warning" | "todo";
export interface WorkflowIssue {
  level: WorkflowLevel;
  /** Step of docs/PRODUCTION_WORKFLOW.md this belongs to. */
  step: StepId;
  file: string;
  message: string;
}

/** The sixteen production steps, in order. */
export const STEPS = [
  { id: "brief", title: "Creative brief" },
  { id: "research", title: "Research" },
  { id: "script", title: "Script" },
  { id: "storyboard", title: "Storyboard" },
  { id: "style", title: "Style Pack" },
  { id: "assets", title: "Find existing assets" },
  { id: "components", title: "Find existing components" },
  { id: "missing", title: "Decide what is missing" },
  { id: "scenes", title: "Build the scenes" },
  { id: "audio", title: "Narration and audio" },
  { id: "preview", title: "Preview render" },
  { id: "technical-qa", title: "Technical QA" },
  { id: "artistic-qa", title: "Artistic QA" },
  { id: "revision", title: "Revision" },
  { id: "production", title: "Production render" },
  { id: "delivery", title: "Delivery" },
] as const;
export type StepId = (typeof STEPS)[number]["id"];
