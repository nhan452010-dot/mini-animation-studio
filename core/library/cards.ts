/** Turns what the studio already declares (registry document, style.json, metadata.json) into cards. */
import type { AssetMetadata, AssetStatus } from "../assets/metadata";
import { RESOURCE_CATEGORIES, type InstalledStylePack, type ResourceStatus, type StyleRegistry } from "../style-registry";
import type { ResourceCard } from "./types";

const plain = (cell: string) => cell.replace(/`/g, "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1").trim();
const orUndefined = (s: string | undefined) => (s && s !== "—" ? s : undefined);

/** "Validated with estimated timings" → "validated". The document's words are the engine's ladder. */
export function maturityToStatus(text: string): ResourceStatus {
  const t = text.toLowerCase();
  if (t.startsWith("research")) return "research";
  if (t.startsWith("experimental")) return "experimental";
  if (t.startsWith("technical implementation")) return "implemented";
  if (t.startsWith("validated")) return "validated";
  if (t.startsWith("production")) return "production";
  if (t.startsWith("artistically approved")) return "approved";
  if (t.startsWith("deprecated")) return "deprecated";
  throw new Error(`Unknown maturity "${text}" in the capability registry.`);
}

/** Splits a table row; a pipe inside `code` is text. */
const tableCells = (row: string): string[] => {
  const code: string[] = [];
  return row
    .replace(/`[^`]*`/g, (c) => `\u0000${code.push(c) - 1}\u0000`)
    .replace(/^\||\|\s*$/g, "")
    .split("|")
    .map((c) => c.replace(/\u0000(\d+)\u0000/g, (_, i: string) => code[Number(i)]!).trim());
};

/**
 * Reads the capability tables of docs/CAPABILITY_REGISTRY.md, so the document stays the only place
 * where an engine capability is described. A location is relative to the folder named in the heading
 * above its table, e.g. "### Animation (`core/animation/`, …)".
 */
export function capabilityCards(markdown: string): ResourceCard[] {
  const cards: ResourceCard[] = [];
  let base = "";
  let header: string[] | null = null;
  for (const line of markdown.split("\n")) {
    if (line.startsWith("#")) {
      base = /\(`(core\/[^`]*)`/.exec(line)?.[1] ?? "";
      header = null;
      continue;
    }
    if (!line.startsWith("|")) {
      header = null;
      continue;
    }
    const cells = tableCells(line);
    if (!header) {
      header = cells.map((c) => c.trim().toLowerCase());
      continue;
    }
    if (!header.includes("capability id") || /^[\s:-]+$/.test(cells.join(""))) continue;
    const cell = (name: string) => plain(cells[header!.indexOf(name)] ?? "");
    const id = cell("capability id");
    if (!/^[a-z]+\.[a-z-]+$/.test(id)) continue; // "(tooling)" rows
    const what = cell("what");
    cards.push({
      ref: `core:${id}`,
      layer: "core",
      category: id.split(".")[0]!,
      name: id.split(".")[1]!.replace(/-/g, " "),
      description: what,
      location: cell("location").split(", ").map((p) => (p.startsWith("core/") || p.startsWith("scripts/") || p.startsWith("src/") || p.startsWith("dependency") ? p : base + p)).join(", "),
      status: maturityToStatus(cell("maturity")),
      styles: ["*"],
      tags: [],
      limitations: orUndefined(cell("known limitations")),
      example: orUndefined(cell("example")),
    });
  }
  return cards;
}

function packCards(registry: StyleRegistry, pack: InstalledStylePack): ResourceCard[] {
  const { id } = pack.manifest;
  const root = pack.root ?? "(registered in memory)";
  // A pack that inherits from or depends on this one can use its resources too.
  const users = registry.list().filter((p) => registry.searchOrder(p).some((q) => q.key === pack.key)).map((p) => p.manifest.id);
  return RESOURCE_CATEGORIES.flatMap((category) =>
    pack.manifest.provides[category].map((e): ResourceCard => ({
      ref: `style:${id}/${category}/${e.id}`,
      layer: "style",
      category,
      name: e.id.replace(/[-_.]/g, " "),
      description: e.description ?? "",
      location: e.file ? `${root}/${e.file}` : `${root}/index.ts`,
      status: e.status,
      styles: [...new Set(users)],
      tags: e.tags ?? [],
      replacedBy: e.replacedBy && `style:${id}/${category}/${e.replacedBy}`,
    })),
  );
}

/** Resources of every installed pack. With several versions of a pack, the newest describes the resource. */
export function styleCards(registry: StyleRegistry): ResourceCard[] {
  const cards = new Map<string, ResourceCard>();
  for (const card of registry.list().flatMap((p) => packCards(registry, p))) {
    const newer = cards.get(card.ref);
    if (newer) newer.styles = [...new Set([...newer.styles, ...card.styles])];
    else cards.set(card.ref, card);
  }
  return [...cards.values()];
}

const ASSET_STATUS: Record<AssetStatus, ResourceStatus> = { experimental: "experimental", candidate: "implemented", approved: "approved", deprecated: "deprecated" };
export const assetRef = (a: Pick<AssetMetadata, "scope" | "owner" | "id">): string => `asset:${a.scope === "shared" ? "shared" : `${a.scope}/${a.owner}`}/${a.id}`;

export const assetCard = (meta: AssetMetadata, location: string): ResourceCard => ({
  ref: assetRef(meta),
  layer: "asset",
  category: meta.type,
  name: meta.name,
  description: meta.description ?? "",
  location,
  status: ASSET_STATUS[meta.status],
  // A style's own asset stays with that style unless its metadata names others.
  styles: meta.compatibleStyles,
  tags: meta.tags,
  limitations: meta.rights.restrictions,
  replacedBy: meta.replacedBy && assetRef({ ...meta, id: meta.replacedBy }),
});
