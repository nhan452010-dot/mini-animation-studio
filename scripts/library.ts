/**
 * The studio's resource library (docs/RESOURCE_LIBRARY.md).
 *
 *   npm run library:search -- "wind grass" [--style celestial] [--category environments] [--layer core|style|asset|project]
 *                              [--min-status validated] [--project my-video] [--details]
 *   npm run library:search -- --style celestial       lists everything that style can use
 *   npm run library:candidates                        things made in projects that wait for a promotion decision
 *   npm run library:check                             validates every asset
 */
import { parseArgs } from "node:util";
import { LIBRARY_LAYERS, searchLibrary, type LibraryLayer, type ResourceCard } from "../core/library";
import { loadLibrary } from "../core/library/node/load";
import { RESOURCE_STATUSES, type ResourceStatus } from "../core/style-registry";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    style: { type: "string", multiple: true },
    category: { type: "string" },
    layer: { type: "string" },
    "min-status": { type: "string" },
    project: { type: "string" },
    details: { type: "boolean", default: false },
  },
});
const [command, ...rest] = positionals;
const { cards, issues } = loadLibrary(process.cwd());
const oneOf = <T extends string>(value: string | undefined, allowed: readonly T[], flag: string): T | undefined => {
  if (value === undefined || (allowed as readonly string[]).includes(value)) return value as T | undefined;
  console.error(`${flag} is one of ${allowed.join(", ")}.`);
  process.exit(2);
};
const TITLE: Record<LibraryLayer, string> = {
  core: "1. Core Engine",
  style: "2. Style Packs",
  asset: "3. Assets",
  project: "4. Made in other projects (not promoted: adapt a copy or promote first)",
};
const print = (list: ResourceCard[], details: boolean) => {
  for (const layer of LIBRARY_LAYERS) {
    const own = list.filter((c) => c.layer === layer);
    if (!own.length) continue;
    console.log(`\n${TITLE[layer]}`);
    for (const c of own) {
      console.log(`  ${c.ref}  [${c.status}]  ${c.description || c.name}`);
      if (!details) continue;
      console.log(`      where    ${c.location}\n      styles   ${c.styles.join(", ")}`);
      if (c.example) console.log(`      example  ${c.example}`);
      if (c.limitations) console.log(`      limits   ${c.limitations}`);
    }
  }
};

if (command === "search") {
  const hits = searchLibrary(cards, {
    query: rest.join(" "),
    styles: values.style,
    category: values.category,
    layer: oneOf(values.layer, LIBRARY_LAYERS, "--layer"),
    minStatus: oneOf<ResourceStatus>(values["min-status"], RESOURCE_STATUSES, "--min-status"),
    project: values.project,
  });
  print(hits.map((h) => h.card), values.details || (rest.length > 0 && hits.length <= 5));
  console.log(`\n${hits.length} result(s)${rest.length ? ` for "${rest.join(" ")}"` : ""}.`);
} else if (command === "candidates") {
  const open = cards.filter((c) => c.layer === "project");
  print(open, true);
  console.log(`\n${open.length} candidate(s).`);
} else if (command === "check") {
  for (const i of issues) console.log(`  ${i.level === "error" ? "ERROR" : "warn "} ${i.message}`);
  const n = (l: LibraryLayer) => cards.filter((c) => c.layer === l).length;
  console.log(`${n("core")} engine capabilities, ${n("style")} style resources, ${n("asset")} assets, ${n("project")} project candidates.`);
  process.exit(issues.some((i) => i.level === "error") ? 1 : 0);
} else {
  console.error("Commands: search, candidates, check. See the top of scripts/library.ts.");
  process.exit(2);
}
