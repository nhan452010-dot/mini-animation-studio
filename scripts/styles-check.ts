/**
 * Validates every Style Pack: manifests and referenced files on disk, the dependency graph,
 * engine/capability compatibility, and the runtime registration in styles/index.ts.
 *   npm run styles:check
 */
import path from "node:path";
import type { StyleIssue } from "../core/style-registry";
import { registryFromDisk } from "../core/style-registry/node/discover";

const STYLES_DIR = path.resolve("styles");
const print = (i: StyleIssue) => console.log(`  ${i.level === "error" ? "ERROR" : "warn "} ${i.code.padEnd(26)} ${i.message}`);
let errors = 0;
const report = (issues: readonly StyleIssue[]) => {
  for (const i of issues) {
    print(i);
    if (i.level === "error") errors++;
  }
};

// 1. On disk: discovery, manifest schema, referenced files, graph/compatibility (manifest only).
const { registry: diskRegistry, discovered } = registryFromDisk(STYLES_DIR);
console.log(`Style Packs on disk (${discovered.length}):`);
for (const d of discovered) {
  console.log(`- ${path.relative(process.cwd(), d.dir)}  ${d.manifest ? `${d.manifest.id}@${d.manifest.version} [${d.manifest.status}]` : "(invalid)"}`);
  report(d.issues);
}
for (const pack of diskRegistry.list()) report(diskRegistry.check(pack.manifest.id, pack.manifest.version).issues);

// 2. Runtime registration (styles/index.ts): implementations vs declarations, and disk/index consistency.
try {
  const { installedStylePacks, createStudioRegistry } = await import("../styles/index");
  const runtime = createStudioRegistry();
  console.log(`\nRegistered in styles/index.ts (${installedStylePacks.length}):`);
  report(runtime.rejectedIssues);
  for (const pack of runtime.list()) {
    console.log(`- ${pack.key}`);
    report(runtime.check(pack.manifest.id, pack.manifest.version).issues);
  }
  const registeredIds = new Set(runtime.list().map((p) => p.manifest.id));
  for (const d of discovered) {
    if (d.manifest && !registeredIds.has(d.manifest.id)) {
      print({ level: "warning", code: "DIRECTORY_MISMATCH", message: `${d.manifest.id} is on disk but not registered in styles/index.ts.` });
    }
  }
  const diskIds = new Set(discovered.map((d) => d.manifest?.id));
  for (const id of registeredIds) {
    if (!diskIds.has(id)) {
      print({ level: "warning", code: "DIRECTORY_MISMATCH", message: `${id} is registered but has no styles/${id}/style.json.` });
    }
  }
} catch (err) {
  errors++;
  console.log(`  ERROR could not load styles/index.ts: ${(err as Error).message}`);
}

console.log(errors ? `\n${errors} error(s).` : "\nAll Style Packs valid.");
process.exit(errors ? 1 : 0);
