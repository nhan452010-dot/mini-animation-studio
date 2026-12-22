import type { AssetMetadata } from "../assets/metadata";
import { searchLibrary, usableWith } from "./search";
import { layerOf, type ResourceCard } from "./types";
import type { Need, ResourcePlan } from "./plan";

export interface LibraryIssue {
  level: "error" | "warning";
  code: string;
  message: string;
}

export interface PlanContext {
  cards: readonly ResourceCard[];
  project: string;
  /** Primary and secondary style ids. */
  styles: readonly string[];
}

/** A hit this good for a recorded query has to be answered before something new is built. */
const STRONG_HIT = 0.8;
const HITS_TO_ANSWER = 3;

/** Checks a project's resource decisions against the library as it is now. */
export function checkResourcePlan(plan: ResourcePlan, { cards, project, styles }: PlanContext): LibraryIssue[] {
  const byRef = new Map(cards.map((c) => [c.ref, c]));
  const issues: LibraryIssue[] = [];
  const add = (level: LibraryIssue["level"], code: string, need: Need, message: string) => issues.push({ level, code, message: `Need "${need.id}": ${message}` });

  for (const need of plan.needs) {
    if (need.ref) {
      const card = byRef.get(need.ref);
      if (!card) add("error", "REF_UNKNOWN", need, `${need.ref} is not in the library.`);
      else {
        if (!usableWith(card, styles)) add("error", "REF_STYLE", need, `${need.ref} belongs to ${card.styles.join(", ")}, not to ${styles.join(", ")}.`);
        // Someone else's unpromoted work may be copied and adapted, but not used in place.
        const inPlace = need.decision === "reuse";
        if (inPlace && card.ref.startsWith("asset:project/") && !card.ref.startsWith(`asset:project/${project}/`)) {
          add("error", "REF_PRIVATE", need, `${need.ref} is private to its project. Promote it to a shared asset, or adapt a copy.`);
        }
        if (inPlace && layerOf(card.ref) === "project") add("error", "REF_PRIVATE", need, `${need.ref} was made for another video and is not promoted yet. Promote it, or adapt a copy and say so in the reason.`);
        if (card.status === "deprecated") add("warning", "REF_DEPRECATED", need, `${need.ref} is deprecated${card.replacedBy ? `; use ${card.replacedBy}` : ""}.`);
        if (card.status === "research") add("warning", "REF_IMMATURE", need, `${need.ref} is still research.`);
      }
    }
    if (need.decision === "create") {
      // What this project made itself is the answer to the need, not an alternative to it.
      const own = (ref: string) => ref.startsWith(`project:${project}/`) || ref.startsWith(`asset:project/${project}/`);
      const answered = new Set(need.considered.map((c) => c.ref));
      const open = new Set<string>();
      for (const query of need.searched) {
        for (const h of searchLibrary(cards, { query, styles: [...styles], project }).filter((x) => x.score >= STRONG_HIT).sort((a, b) => b.score - a.score).slice(0, HITS_TO_ANSWER)) {
          if (!answered.has(h.card.ref) && !own(h.card.ref) && h.card.ref !== need.promotion?.ref) open.add(h.card.ref);
        }
      }
      if (open.size) add("warning", "REUSE_UNANSWERED", need, `its searches find ${[...open].join(", ")}. Reuse one, or say in "considered" why it does not fit.`);
    }
    const p = need.promotion;
    if (p?.state === "promoted" && p.ref) {
      const card = byRef.get(p.ref);
      if (!card) add("error", "PROMOTION_MISSING", need, `is marked promoted, but ${p.ref} is not in the library.`);
      const layer = p.target === "core" ? "core:" : p.target === "shared-asset" ? "asset:shared/" : p.target?.startsWith("style:") ? `${p.target}/` : "style:";
      if (!p.ref.startsWith(layer)) add("error", "PROMOTION_TARGET", need, `${p.ref} does not match the target "${p.target}".`);
    }
  }
  return issues;
}

/** Adapted or created things without any promotion decision. */
export const undecided = (plan: ResourcePlan): Need[] =>
  plan.needs.filter((n) => (n.decision === "adapt" || n.decision === "create") && (!n.promotion || n.promotion.state === "proposed"));

/** Checks across assets: dependencies exist and are not weaker than what needs them. */
export function checkAssetGraph(assets: readonly AssetMetadata[]): LibraryIssue[] {
  const issues: LibraryIssue[] = [];
  const visible = (from: AssetMetadata, id: string) =>
    assets.find((a) => a.id === id && a !== from && a.scope === from.scope && a.owner === from.owner) ?? assets.find((a) => a.id === id && a.scope === "shared");
  for (const a of assets) {
    for (const d of a.dependencies) {
      const dep = visible(a, d);
      if (!dep) issues.push({ level: "error", code: "ASSET_DEPENDENCY", message: `Asset "${a.id}" needs "${d}", which does not exist in its scope or among the shared assets.` });
      else if (a.status === "approved" && dep.status !== "approved") issues.push({ level: "error", code: "ASSET_DEPENDENCY", message: `Asset "${a.id}" is approved but needs "${d}", which is ${dep.status}.` });
    }
    if (a.replacedBy && !visible(a, a.replacedBy)) issues.push({ level: "error", code: "ASSET_REPLACEMENT", message: `Asset "${a.id}" is replaced by "${a.replacedBy}", which does not exist.` });
  }
  return issues;
}
