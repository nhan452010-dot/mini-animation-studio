/**
 * Positions a box inside the safe area of any canvas. Safe areas are inputs: generic margins come
 * from core/render/formats.ts, platform-specific ones belong to a project or delivery profile.
 */
import type { SafeArea } from "../render/formats";

export interface Canvas {
  width: number;
  height: number;
}
export interface Box extends Canvas {
  x: number;
  y: number;
}
export type Anchor =
  | "top-left" | "top" | "top-right"
  | "left" | "center" | "right"
  | "bottom-left" | "bottom" | "bottom-right";

export const safeBox = (canvas: Canvas, safe: SafeArea): Box => ({
  x: safe.left,
  y: safe.top,
  width: Math.max(0, canvas.width - safe.left - safe.right),
  height: Math.max(0, canvas.height - safe.top - safe.bottom),
});

/** Moves a box by the smallest amount that brings it inside `bounds`; larger boxes align to the top-left. */
export const clampBox = (box: Box, bounds: Box): Box => ({
  ...box,
  x: Math.max(bounds.x, Math.min(box.x, bounds.x + bounds.width - box.width)),
  y: Math.max(bounds.y, Math.min(box.y, bounds.y + bounds.height - box.height)),
});

/** Anchors a box in the safe area; `offset` (px, right/down) is clamped so the box stays inside. */
export function placeBox(canvas: Canvas, safe: SafeArea, size: Canvas, anchor: Anchor, offset: { x?: number; y?: number } = {}): Box {
  const b = safeBox(canvas, safe);
  const fx = anchor.endsWith("left") ? 0 : anchor.endsWith("right") ? 1 : 0.5;
  const fy = anchor.startsWith("top") ? 0 : anchor.startsWith("bottom") ? 1 : 0.5;
  return clampBox(
    { x: b.x + (b.width - size.width) * fx + (offset.x ?? 0), y: b.y + (b.height - size.height) * fy + (offset.y ?? 0), ...size },
    b,
  );
}
