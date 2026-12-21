/** Frame-based text animation: per-unit progress and the resulting CSS. Pure functions. */
import { Easing, type EasingFn } from "../animation/easing";
import { staggeredProgress, type StaggerFrom } from "../animation/stagger";

export type RevealUnit = "block" | "line" | "word" | "grapheme";

export interface TextReveal {
  unit: RevealUnit;
  /** First frame of the first unit (composition or sequence frame). */
  start: number;
  /** Frames each unit takes. */
  duration: number;
  /** Frames between units. Default 2. */
  each?: number;
  from?: StaggerFrom;
  /** Default cubic.out (in) and cubic.in (out). */
  easing?: EasingFn;
  fade?: boolean;
  /** Offset at the hidden end, em. */
  dx?: number;
  dy?: number;
  scale?: number;
  /** Blur at the hidden end, em. */
  blur?: number;
  /** Clip each unit to its own line box, for slide-from-behind-the-line reveals. */
  mask?: boolean;
}

export interface UnitStyle {
  opacity: number;
  transform?: string;
  filter?: string;
}

const hidden = (r: TextReveal, amount: number) => ({
  opacity: r.fade === false ? 1 : 1 - amount,
  x: (r.dx ?? 0) * amount,
  y: (r.dy ?? 0) * amount,
  scale: 1 + ((r.scale ?? 1) - 1) * amount,
  blur: (r.blur ?? 0) * amount,
});

const round = (v: number) => Math.round(v * 1000) / 1000;

/** Style of one unit at `frame`; `reveal` animates in, `exit` animates out, both optional. */
export function unitStyle(frame: number, index: number, count: number, fontSize: number, reveal?: TextReveal, exit?: TextReveal): UnitStyle {
  const amount = (r: TextReveal, fallback: EasingFn) =>
    staggeredProgress(frame, index, count, r.start, r.duration, { each: r.each ?? 2, from: r.from, itemEasing: r.easing ?? fallback });
  const a = reveal ? hidden(reveal, 1 - amount(reveal, Easing.cubic.out)) : null;
  const b = exit ? hidden(exit, amount(exit, Easing.cubic.in)) : null;
  // Overshooting easings may leave 0…1; opacity and blur must not.
  const opacity = Math.max(0, Math.min(1, (a?.opacity ?? 1) * (b?.opacity ?? 1)));
  const x = round(((a?.x ?? 0) + (b?.x ?? 0)) * fontSize);
  const y = round(((a?.y ?? 0) + (b?.y ?? 0)) * fontSize);
  const s = round((a?.scale ?? 1) * (b?.scale ?? 1));
  const blur = round(Math.max(0, (a?.blur ?? 0) + (b?.blur ?? 0)) * fontSize);
  return {
    opacity: round(opacity),
    transform: x || y || s !== 1 ? `translate(${x}px, ${y}px) scale(${s})` : undefined,
    filter: blur ? `blur(${blur}px)` : undefined,
  };
}
