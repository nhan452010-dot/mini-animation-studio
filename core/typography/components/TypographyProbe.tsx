import { useLayoutEffect } from "react";
import { useCurrentFrame } from "remotion";

export const TYPOGRAPHY_LOG_PREFIX = "__STUDIO_TYPOGRAPHY__";

export interface GlyphRunMeasurement {
  text: string;
  /** Width used by the layout and width the browser painted, composition px. */
  expected: number;
  painted: number;
}

/**
 * Compares the measured width of every rendered text run with what the browser laid out, so a
 * verification render can prove that measurement and paint agree. Technical compositions only.
 */
export const TypographyProbe: React.FC = () => {
  const frame = useCurrentFrame();
  useLayoutEffect(() => {
    const runs: GlyphRunMeasurement[] = Array.from(document.querySelectorAll<HTMLElement>("[data-text-width]")).map((el) => ({
      text: el.textContent ?? "",
      expected: Number(el.dataset.textWidth),
      // offsetWidth is rounded and rects include transforms, so use the untransformed computed width.
      painted: parseFloat(getComputedStyle(el).width),
    }));
    console.log(TYPOGRAPHY_LOG_PREFIX + JSON.stringify({ frame, runs }));
  }, [frame]);
  return null;
};
