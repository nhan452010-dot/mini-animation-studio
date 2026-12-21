/**
 * Node-only: measures layout boxes (elements with data-qa-id) inside the real render browser at
 * selected frames, for typography overflow and safe-zone checks. Requires <QaLayoutProbe /> in
 * the composition.
 */
import { openBrowser, renderStill, selectComposition } from "@remotion/renderer";
import { mkdtempSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { resolveBrowserExecutable, resolveGlBackend } from "../../render/node/environment";
import { LAYOUT_LOG_PREFIX } from "../components/QaLayoutProbe";
import type { LayoutBox } from "../layout-check";

export async function collectLayoutBoxes(options: {
  serveUrl: string;
  compositionId: string;
  frames: number[];
  inputProps?: Record<string, unknown>;
}): Promise<{ boxes: LayoutBox[]; canvas: { width: number; height: number }; framesWithoutProbe: number[] }> {
  const browserExecutable = resolveBrowserExecutable();
  const chromiumOptions = { gl: resolveGlBackend() };
  const inputProps = options.inputProps ?? {};
  const composition = await selectComposition({
    serveUrl: options.serveUrl,
    id: options.compositionId,
    inputProps,
    browserExecutable,
    chromiumOptions,
    logLevel: "error",
  });
  const browser = await openBrowser("chrome", { browserExecutable, chromiumOptions, logLevel: "error" });
  const tmp = mkdtempSync(path.join(os.tmpdir(), "studio-qa-layout-"));
  const boxes: LayoutBox[] = [];
  const framesWithoutProbe: number[] = [];
  try {
    for (const frame of options.frames) {
      let got = false;
      await renderStill({
        serveUrl: options.serveUrl,
        composition,
        frame,
        inputProps,
        output: path.join(tmp, `f${frame}.png`),
        scale: 0.25, // layout is measured in composition pixels; the image itself is not needed
        puppeteerInstance: browser,
        browserExecutable,
        chromiumOptions,
        logLevel: "error",
        overwrite: true,
        onBrowserLog: (log) => {
          if (!log.text.startsWith(LAYOUT_LOG_PREFIX)) return;
          const measured = JSON.parse(log.text.slice(LAYOUT_LOG_PREFIX.length)) as LayoutBox[];
          // Keep the measurement of the requested frame (the page may log neighbouring frames too).
          const own = measured.filter((b) => b.frame === frame);
          if (own.length || measured.length === 0) got = true;
          for (const b of own) if (!boxes.some((x) => x.frame === b.frame && x.id === b.id)) boxes.push(b);
        },
      });
      if (!got) framesWithoutProbe.push(frame);
    }
  } finally {
    await browser.close({ silent: true });
    rmSync(tmp, { recursive: true, force: true });
  }
  return { boxes, canvas: { width: composition.width, height: composition.height }, framesWithoutProbe };
}
