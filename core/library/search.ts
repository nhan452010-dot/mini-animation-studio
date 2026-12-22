import { RESOURCE_STATUSES, type ResourceStatus } from "../style-registry";
import { LIBRARY_LAYERS, type LibraryLayer, type ResourceCard } from "./types";

export interface SearchOptions {
  /** Free text; every word is looked for in id, name, tags and description. Empty lists everything. */
  query?: string;
  category?: string;
  layer?: LibraryLayer;
  /** Keep resources usable with at least one of these styles. */
  styles?: string[];
  /** Lowest acceptable maturity. Deprecated resources never match. */
  minStatus?: ResourceStatus;
  /** Project that asks: its own resources are listed, other projects' private assets are not. */
  project?: string;
}
export interface SearchHit {
  card: ResourceCard;
  score: number;
}

/** Lower-case without diacritics; "đ" → "d". */
export const fold = (s: string): string => s.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
/** Words with simple English plurals removed, so "clouds" finds "cloud". */
const words = (s: string): string[] =>
  fold(s).split(/[^a-z0-9]+/).filter((w) => w.length > 1).map((w) => (w.length > 3 ? w.replace(/(?:ies)$/, "y").replace(/([^s])s$/, "$1") : w));

const match = (term: string, haystack: readonly string[]): number =>
  haystack.includes(term) ? 1 : term.length > 2 && haystack.some((w) => w.startsWith(term) || (w.length > 3 && term.length - w.length <= 3 && term.startsWith(w))) ? 0.6 : 0;

function score(card: ResourceCard, terms: readonly string[]): number {
  const strong = words(`${card.ref} ${card.name} ${card.category} ${card.tags.join(" ")}`);
  const weak = words(card.description);
  let sum = 0;
  for (const t of terms) sum += Math.max(match(t, strong), 0.5 * match(t, weak));
  return sum / terms.length;
}

export const usableWith = (card: ResourceCard, styles: readonly string[]): boolean =>
  card.styles.includes("*") || styles.some((s) => card.styles.includes(s));

/** Project assets are private to their project; made-by-project cards are visible as promotion candidates. */
const visibleTo = (card: ResourceCard, project: string | undefined): boolean =>
  !card.ref.startsWith("asset:project/") || (project !== undefined && card.ref.startsWith(`asset:project/${project}/`));

const rank = (s: ResourceStatus) => RESOURCE_STATUSES.indexOf(s);

/** Hits in search order: engine, Style Pack, assets, then what other projects made. Best first in each. */
export function searchLibrary(cards: readonly ResourceCard[], o: SearchOptions = {}): SearchHit[] {
  const terms = words(o.query ?? "");
  return cards
    .filter(
      (c) =>
        c.status !== "deprecated" &&
        (!o.layer || c.layer === o.layer) &&
        (!o.category || c.category === o.category) &&
        (!o.styles?.length || usableWith(c, o.styles)) &&
        (!o.minStatus || rank(c.status) >= rank(o.minStatus)) &&
        visibleTo(c, o.project),
    )
    .map((card) => ({ card, score: terms.length ? score(card, terms) : 1 }))
    .filter((h) => h.score >= 0.25)
    .sort(
      (a, b) =>
        LIBRARY_LAYERS.indexOf(a.card.layer) - LIBRARY_LAYERS.indexOf(b.card.layer) ||
        b.score - a.score ||
        rank(b.card.status) - rank(a.card.status) ||
        a.card.ref.localeCompare(b.card.ref),
    );
}
