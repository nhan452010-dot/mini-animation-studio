/**
 * Renders the core/typography demos and checks the result in the real render browser:
 * measured widths equal painted widths, boxes stay in the safe area without overflow, and every
 * character has a glyph in the neutral font set.
 *
 *   npm run typography:verify [-- --out out/typography]
 */
import { openBrowser, renderStill, selectComposition } from "@remotion/renderer";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { DEFAULT_QA_THRESHOLDS } from "../core/qa/config";
import { LAYOUT_LOG_PREFIX } from "../core/qa/components/QaLayoutProbe";
import { checkLayout, type LayoutBox } from "../core/qa/layout-check";
import { marginSafeArea } from "../core/render/formats";
import { resolveBrowserExecutable, resolveGlBackend } from "../core/render/node/environment";
import { bundleStudio } from "../core/render/node/render";
import { TYPOGRAPHY_LOG_PREFIX, type GlyphRunMeasurement } from "../core/typography/components/TypographyProbe";

const { values } = parseArgs({ options: { out: { type: "string", default: "out/typography" } } });
const outDir = path.resolve(values.out);
mkdirSync(outDir, { recursive: true });

/** Settled frames only: text that is still sliding in leaves its box on purpose. */
const CASES: { id: string; frames: number[]; margin: number }[] = [
  { id: "Core-Typography-Glyphs", frames: [0], margin: 0.04 },
  { id: "Core-Typography-Layout", frames: [0], margin: 0.04 },
  { id: "Core-Typography-Science", frames: [0], margin: 0.04 },
  { id: "Core-Typography-Motion", frames: [60, 85], margin: 0.04 },
  { id: "Core-Typography-Subtitles", frames: [20, 150, 300, 400], margin: 0.1 },
  { id: "Core-Typography-Subtitles-Wide", frames: [20, 150, 300, 400], margin: 0.1 },
];
/** Painted and measured widths may differ by layout rounding (1/64 px), never by a glyph. */
const WIDTH_TOLERANCE_PX = 0.75;

const { serveUrl } = await bundleStudio();
const browserExecutable = resolveBrowserExecutable();
const chromiumOptions = { gl: resolveGlBackend() };
const browser = await openBrowser("chrome", { browserExecutable, chromiumOptions, logLevel: "error" });
const rows: string[] = [];
let failed = false;
try {
  const jobs = CASES.flatMap((c) => c.frames.map((frame) => ({ ...c, frame })));
  rows.length = jobs.length;
  let next = 0;
  const worker = async () => {
    for (let i = next++; i < jobs.length; i = next++) {
      const { frame, ...c } = jobs[i];
      const composition = await selectComposition({ serveUrl, id: c.id, inputProps: {}, browserExecutable, chromiumOptions, puppeteerInstance: browser, logLevel: "error" });
      const boxes: LayoutBox[] = [];
      const runs: GlyphRunMeasurement[] = [];
      const errors: string[] = [];
      await renderStill({
        serveUrl, composition, frame, inputProps: {}, browserExecutable, chromiumOptions, puppeteerInstance: browser, logLevel: "error",
        output: path.join(outDir, `${c.id}_f${String(frame).padStart(4, "0")}.png`),
        overwrite: true,
        onBrowserLog: ({ text, type }) => {
          if (text.startsWith(LAYOUT_LOG_PREFIX)) boxes.push(...(JSON.parse(text.slice(LAYOUT_LOG_PREFIX.length)) as LayoutBox[]).filter((b) => b.frame === frame));
          else if (text.startsWith(TYPOGRAPHY_LOG_PREFIX)) {
            const m = JSON.parse(text.slice(TYPOGRAPHY_LOG_PREFIX.length)) as { frame: number; runs: GlyphRunMeasurement[] };
            if (m.frame === frame) runs.push(...m.runs);
          } else if (type === "error") errors.push(text);
        },
      });
      const issues = checkLayout(boxes, composition, marginSafeArea(composition.width, composition.height, c.margin), structuredClone(DEFAULT_QA_THRESHOLDS));
      const worst = runs.reduce((w, r) => (Math.abs(r.painted - r.expected) > Math.abs(w.painted - w.expected) ? r : w), { text: "", expected: 0, painted: 0 });
      const delta = Math.abs(worst.painted - worst.expected);
      if (!runs.length || !boxes.length) errors.push("No measurements arrived from the page.");
      if (delta > WIDTH_TOLERANCE_PX) errors.push(`"${worst.text}" was measured ${worst.expected.toFixed(2)} px but painted ${worst.painted.toFixed(2)} px.`);
      errors.push(...issues.map((i) => i.message));
      if (errors.length) failed = true;
      rows[i] = `| ${c.id} | ${frame} | ${boxes.length} | ${runs.length} | ${delta.toFixed(3)} | ${errors.length ? `FAIL: ${errors.join(" ").replace(/\|/g, "\\|")}` : "PASS"} |`;
      console.log(rows[i]);
    }
  };
  await Promise.all([worker(), worker()]); // two tabs: the measured optimum on 4 cores (ADR-009)
} finally {
  await browser.close({ silent: true });
}
const report = [
  "# Typography verification",
  "",
  "Widths: largest difference between the measured width of a text run and the width the browser painted.",
  "",
  "| Composition | Frame | Boxes checked | Text runs | Max width difference (px) | Result |",
  "|---|---:|---:|---:|---:|---|",
  ...rows,
  "",
].join("\n");
writeFileSync(path.join(outDir, "report.md"), report);
console.log(failed ? "\nFAIL" : "\nPASS", path.join(outDir, "report.md"));
process.exit(failed ? 1 : 0);
