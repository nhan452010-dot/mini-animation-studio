/** Node-only: builds the resource index from the repository. */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { assetSize, describeAsset, listAssets, loadAsset, undeclaredFiles } from "../../assets/node/library";
import type { AssetMetadata } from "../../assets/metadata";
import type { StyleRegistry } from "../../style-registry";
import { registryFromDisk } from "../../style-registry/node/discover";
import { assetCard, capabilityCards, styleCards } from "../cards";
import { checkAssetGraph, type LibraryIssue } from "../check";
import { ResourcePlanSchema, type ResourcePlan } from "../plan";
import type { ResourceCard } from "../types";

export interface Library {
  cards: ResourceCard[];
  registry: StyleRegistry;
  issues: LibraryIssue[];
}

/** Packs on disk by manifest, with repository-relative roots. */
export function diskRegistry(root: string): StyleRegistry {
  const { registry } = registryFromDisk(path.join(root, "styles"));
  for (const p of registry.list()) if (p.root) p.root = path.relative(root, p.root).split(path.sep).join("/");
  return registry;
}

const projectIds = (root: string): string[] => {
  const dir = path.join(root, "projects");
  return existsSync(dir) ? readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory() && !/^[._]/.test(d.name)).map((d) => d.name).sort() : [];
};

/** What a project made and has not promoted: visible to others, but not reusable as is. */
export function projectCards(project: string, plan: ResourcePlan, styles: string[]): ResourceCard[] {
  return plan.needs
    .filter((n) => (n.decision === "adapt" || n.decision === "create") && n.promotion?.state !== "promoted" && n.promotion?.state !== "declined")
    .map((n) => ({
      ref: `project:${project}/${n.id}`,
      layer: "project",
      category: n.category,
      name: n.id.replace(/-/g, " "),
      description: n.need,
      location: `projects/${project}/${n.output}`,
      status: "experimental",
      styles: n.promotion?.styles.length ? n.promotion.styles : styles,
      tags: [],
    }));
}

/**
 * Loads every resource. A broken asset or project becomes an issue and the rest stays searchable.
 * `registry` replaces the packs on disk, e.g. for projects that use test fixtures.
 */
export function loadLibrary(root: string, registry = diskRegistry(root)): Library {
  const issues: LibraryIssue[] = [];
  const cards = [...capabilityCards(readFileSync(path.join(root, "docs/CAPABILITY_REGISTRY.md"), "utf8")), ...styleCards(registry)];

  const assets: AssetMetadata[] = [];
  for (const location of listAssets(root)) {
    try {
      const asset = loadAsset(location);
      assets.push(asset.meta);
      cards.push(assetCard(asset.meta, path.relative(root, asset.dir).split(path.sep).join("/")));
      const extra = undeclaredFiles(asset);
      if (extra.length) issues.push({ level: "error", code: "ASSET_FILES", message: `${describeAsset(asset)}: metadata.json does not list ${extra.join(", ")}.` });
      const size = assetSize(asset);
      const budget = asset.meta.technical.maxBytes;
      if (budget && size > budget) issues.push({ level: "error", code: "ASSET_SIZE", message: `${describeAsset(asset)}: ${size} bytes, over its budget of ${budget}.` });
    } catch (error) {
      issues.push({ level: "error", code: "ASSET_INVALID", message: `${describeAsset(location)}: ${(error as Error).message}` });
    }
  }
  issues.push(...checkAssetGraph(assets));

  for (const id of projectIds(root)) {
    const file = path.join(root, "projects", id, "resources.json");
    if (!existsSync(file)) continue;
    try {
      const plan = ResourcePlanSchema.parse(JSON.parse(readFileSync(file, "utf8")));
      const config = JSON.parse(readFileSync(path.join(root, "projects", id, "project.json"), "utf8")) as { primaryStyle?: string };
      cards.push(...projectCards(id, plan, config.primaryStyle ? [config.primaryStyle] : ["*"]));
    } catch {
      // `npm run project:check` reports what is wrong with a project; the library only skips it.
    }
  }
  return { cards, registry, issues };
}
