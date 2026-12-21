/**
 * Typography overflow and safe-zone checks on measured layout boxes.
 * Boxes come from <QaLayoutProbe> (core/qa/components/QaLayoutProbe.tsx) during a QA render.
 */
import type { SafeArea } from "../render/formats";
import type { QaThresholds } from "./config";
import type { QaIssue } from "./types";

export interface LayoutBox {
  id: string;
  frame: number;
  /** Bounding box in composition pixels. */
  x: number;
  y: number;
  width: number;
  height: number;
  scrollWidth: number;
  scrollHeight: number;
  clientWidth: number;
  clientHeight: number;
  /** Text content length, for reporting. */
  textLength?: number;
}

export function checkLayout(boxes: LayoutBox[], canvas: { width: number; height: number }, safeArea: SafeArea, th: QaThresholds): QaIssue[] {
  const issues: QaIssue[] = [];
  const tol = th.layout.safeAreaTolerancePx;
  for (const b of boxes) {
    const right = b.x + b.width;
    const bottom = b.y + b.height;
    const outsideCanvas = b.x < -tol || b.y < -tol || right > canvas.width + tol || bottom > canvas.height + tol;
    const safe = { left: safeArea.left, top: safeArea.top, right: canvas.width - safeArea.right, bottom: canvas.height - safeArea.bottom };
    const outsideSafe = b.x < safe.left - tol || b.y < safe.top - tol || right > safe.right + tol || bottom > safe.bottom + tol;
    if (outsideCanvas || outsideSafe) {
      const sides = [
        b.x < safe.left - tol ? `left by ${Math.round(safe.left - b.x)} px` : null,
        b.y < safe.top - tol ? `top by ${Math.round(safe.top - b.y)} px` : null,
        right > safe.right + tol ? `right by ${Math.round(right - safe.right)} px` : null,
        bottom > safe.bottom + tol ? `bottom by ${Math.round(bottom - safe.bottom)} px` : null,
      ].filter(Boolean);
      issues.push({
        check: "layout-safe-area",
        severity: "error",
        frames: [b.frame, b.frame],
        message: `"${b.id}" ${outsideCanvas ? "leaves the frame" : "leaves the safe area"} at frame ${b.frame} (${sides.join(", ")}).`,
        measured: { x: Math.round(b.x), y: Math.round(b.y), width: Math.round(b.width), height: Math.round(b.height) },
      });
    }
    const ox = b.scrollWidth - b.clientWidth;
    const oy = b.scrollHeight - b.clientHeight;
    if (ox > th.layout.overflowTolerancePx || oy > th.layout.overflowTolerancePx) {
      issues.push({
        check: "layout-overflow",
        severity: "error",
        frames: [b.frame, b.frame],
        message: `Text in "${b.id}" overflows its box at frame ${b.frame} (${ox > 0 ? `${ox} px horizontally` : ""}${ox > 0 && oy > 0 ? ", " : ""}${oy > 0 ? `${oy} px vertically` : ""}).`,
        measured: { overflowX: ox, overflowY: oy },
      });
    }
  }
  return issues;
}
