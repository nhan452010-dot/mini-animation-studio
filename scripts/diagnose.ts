/**
 * Rendering environment diagnostics.
 *   npm run diagnose                 # full check incl. WebGL probe in the render browser
 *   npm run diagnose -- --quick      # skip bundling / WebGL
 *   npm run diagnose -- --json out/diagnostics.json
 */
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { formatDiagnostics, runDiagnostics } from "../core/render/node/diagnostics";

const { values } = parseArgs({ options: { quick: { type: "boolean", default: false }, json: { type: "string" } } });
const report = await runDiagnostics({ skipWebGL: values.quick });
console.log(formatDiagnostics(report));
if (values.json) {
  mkdirSync(path.dirname(path.resolve(values.json)), { recursive: true });
  writeFileSync(values.json, JSON.stringify(report, null, 2));
  console.log(`\nWrote ${values.json}`);
}
process.exit(report.ok ? 0 : 1);
