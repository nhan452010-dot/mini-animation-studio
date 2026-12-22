/**
 * `resources.json` of a video project: what the video needs, what was searched, and whether each need
 * is met by reusing, adapting or creating something. New things carry a promotion decision, which is
 * how the studio's library grows. Nothing is promoted automatically (docs/RESOURCE_LIBRARY.md).
 */
import { z } from "zod";
import { ASSET_TYPES, assetId, isoDate } from "../assets/metadata";
import { RESOURCE_CATEGORIES } from "../style-registry";
import { REF_RE } from "./types";

const text = z.string().trim().min(1);
const ref = z.string().regex(REF_RE, "must be a library ref such as core:animation.spring or style:<id>/<category>/<id>");

/** "engine" = a Core Engine capability; otherwise a Style Pack category or an asset type. */
export const NEED_CATEGORIES = [...new Set(["engine", ...RESOURCE_CATEGORIES, ...ASSET_TYPES])] as const;
export const DECISIONS = ["open", "reuse", "adapt", "create", "drop"] as const;
export type Decision = (typeof DECISIONS)[number];

/** Every check needs evidence (a test, a render, a document), not only a yes. */
export const PROMOTION_CHECKS = {
  general: "Useful beyond this video; no project text, timing or colours baked in",
  technical: "Deterministic, tested, acceptable render cost",
  visual: "Inspected in real renders, in a second context where possible",
  documented: "Usage, parameters and limits are written down",
  metadata: "Id, category, status, rights and compatible styles are recorded",
} as const;
export type PromotionCheck = keyof typeof PROMOTION_CHECKS;

const Check = z.strictObject({ pass: z.boolean(), evidence: text });
const PromotionSchema = z
  .strictObject({
    state: z.enum(["proposed", "approved", "promoted", "declined"]),
    /** core = new engine capability; shared-library = a library pack other packs depend on. */
    target: z.union([z.enum(["core", "shared-asset", "shared-library"]), z.string().regex(/^style:[a-z][a-z0-9-]{1,39}$/)]).optional(),
    styles: z.array(z.union([assetId, z.literal("*")])).default([]),
    checks: z.strictObject({ general: Check, technical: Check, visual: Check, documented: Check, metadata: Check }).partial().default({}),
    review: z.strictObject({ by: text, date: isoDate, notes: text }).optional(),
    /** Address in the library once promoted. */
    ref: ref.optional(),
  })
  .superRefine((p, ctx) => {
    const fail = (path: string, message: string) => ctx.addIssue({ code: "custom", path: [path], message });
    if (p.state !== "proposed" && !p.review) fail("review", `"${p.state}" needs a review (by, date, notes)`);
    if (p.state !== "approved" && p.state !== "promoted") return;
    if (!p.target) fail("target", "say where it goes: core, shared-asset, shared-library or style:<id>");
    if (!p.styles.length) fail("styles", "list the compatible styles, or \"*\"");
    for (const c of Object.keys(PROMOTION_CHECKS) as PromotionCheck[]) {
      if (!p.checks[c]?.pass) fail("checks", `"${c}" has not passed: ${PROMOTION_CHECKS[c]}`);
    }
    if (p.state === "promoted" && !p.ref) fail("ref", "a promoted resource records its library ref");
  });

export const NeedSchema = z
  .strictObject({
    id: assetId,
    need: text,
    category: z.enum(NEED_CATEGORIES as unknown as [string, ...string[]]),
    /** Storyboard scenes that use it; empty = the whole video. */
    scenes: z.array(assetId).default([]),
    /** Queries given to `npm run library:search`, so the search can be repeated. */
    searched: z.array(text).default([]),
    /** What the search found and why it was or was not chosen. */
    considered: z.array(z.strictObject({ ref, why: text })).default([]),
    decision: z.enum(DECISIONS).default("open"),
    /** Resource that is reused or adapted. */
    ref: ref.optional(),
    reason: text.optional(),
    /** File or folder in the project that holds the adapted or new thing. */
    output: z.string().regex(/^(?!\/)(?!.*(?:^|\/)\.\.(?:\/|$)).+$/, "must be a path inside the project").optional(),
    promotion: PromotionSchema.optional(),
  })
  .superRefine((n, ctx) => {
    const fail = (path: string, message: string) => ctx.addIssue({ code: "custom", path: [path], message });
    if (n.decision === "open") return;
    const makes = n.decision === "adapt" || n.decision === "create";
    if (!n.reason) fail("reason", `"${n.decision}" needs a reason`);
    if (n.decision !== "drop" && !n.searched.length) fail("searched", "search the library before deciding (npm run library:search)");
    if ((n.decision === "reuse" || n.decision === "adapt") && !n.ref) fail("ref", `"${n.decision}" needs the ref of the existing resource`);
    if (n.decision === "create" && n.ref) fail("ref", 'something new has no ref; use "adapt" when it starts from an existing resource');
    if (makes && !n.output) fail("output", `"${n.decision}" records where the result is`);
    if (!makes && (n.output || n.promotion)) fail(n.output ? "output" : "promotion", "only adapted or created things have an output and a promotion decision");
  });
export type Need = z.output<typeof NeedSchema>;

export const ResourcePlanSchema = z
  .strictObject({ needs: z.array(NeedSchema) })
  .superRefine((p, ctx) => {
    const seen = new Set<string>();
    p.needs.forEach((n, i) => {
      if (seen.has(n.id)) ctx.addIssue({ code: "custom", path: ["needs", i, "id"], message: `duplicate need "${n.id}"` });
      seen.add(n.id);
    });
  });
export type ResourcePlan = z.output<typeof ResourcePlanSchema>;
export type ResourcePlanInput = z.input<typeof ResourcePlanSchema>;
