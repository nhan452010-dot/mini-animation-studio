import { useLayoutEffect, useRef } from "react";
import { useCurrentFrame } from "remotion";

/** Console prefix carrying layout measurements to Node (core/qa/node/layout.ts). */
export const LAYOUT_LOG_PREFIX = "__STUDIO_QA_LAYOUT__";

const ORIGIN_SIZE = 100;

/**
 * Measures every element marked with `data-qa-id` after each frame renders and logs the boxes in
 * composition pixels. Place it directly inside the composition's root <AbsoluteFill>: an invisible
 * 100 px marker at the root's top-left corner gives the origin and the CSS scale, so the boxes do
 * not depend on where or how large the renderer or the Studio places the canvas.
 *
 * Mark text containers: <div data-qa-id="title">…</div>. Give boxes a fixed size where overflow
 * matters; overflow is scrollWidth/Height beyond clientWidth/Height. Harmless in normal renders
 * (one console line per frame); include it only in compositions you want to measure.
 */
export const QaLayoutProbe: React.FC = () => {
  const frame = useCurrentFrame();
  const origin = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const o = origin.current?.getBoundingClientRect();
    if (!o) return;
    const scale = o.width / ORIGIN_SIZE || 1;
    const boxes = Array.from(document.querySelectorAll<HTMLElement>("[data-qa-id]")).map((el) => {
      const r = el.getBoundingClientRect();
      return {
        id: el.dataset.qaId ?? "",
        frame,
        x: (r.x - o.x) / scale,
        y: (r.y - o.y) / scale,
        width: r.width / scale,
        height: r.height / scale,
        scrollWidth: el.scrollWidth,
        scrollHeight: el.scrollHeight,
        clientWidth: el.clientWidth,
        clientHeight: el.clientHeight,
        textLength: el.textContent?.length ?? 0,
      };
    });
    console.log(LAYOUT_LOG_PREFIX + JSON.stringify(boxes));
  }, [frame]);
  return (
    <div
      ref={origin}
      aria-hidden
      style={{ position: "absolute", left: 0, top: 0, width: ORIGIN_SIZE, height: ORIGIN_SIZE, visibility: "hidden", pointerEvents: "none" }}
    />
  );
};
