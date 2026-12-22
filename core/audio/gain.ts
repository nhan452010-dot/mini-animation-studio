/** Gain curves as pure functions of time. */
import type { Ducking, Fade, FadeCurve } from "./schema";

export const dbToGain = (db: number): number => 10 ** (db / 20);
export const gainToDb = (gain: number): number => (gain > 0 ? 20 * Math.log10(gain) : -Infinity);

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
const smooth = (x: number) => x * x * (3 - 2 * x);

/** Fade position 0-1 to gain 0-1. Two equal-power fades crossing keep the power of unrelated sounds constant. */
export function fadeGain(x: number, curve: FadeCurve): number {
  const p = clamp01(x);
  if (curve === "linear") return p;
  if (curve === "equal-power") return Math.sin((p * Math.PI) / 2);
  return p === 0 ? 0 : dbToGain(-60 * (1 - p)); // even steps in dB
}

/** Gain of the fades of a clip at `t` seconds after its start. */
export function clipFades(t: number, duration: number, fadeIn?: Fade, fadeOut?: Fade): number {
  let g = 1;
  if (fadeIn && fadeIn.seconds > 0) g *= fadeGain(t / fadeIn.seconds, fadeIn.curve);
  if (fadeOut && fadeOut.seconds > 0) g *= fadeGain((duration - t) / fadeOut.seconds, fadeOut.curve);
  return g;
}

/** Automation in dB at `t`: linear between points, constant outside them. */
export function automationDb(t: number, points: readonly { at: number; gain: number }[]): number {
  if (!points.length) return 0;
  const next = points.findIndex((p) => p.at > t);
  if (next === 0) return points[0]!.gain;
  if (next < 0) return points[points.length - 1]!.gain;
  const [a, b] = [points[next - 1]!, points[next]!];
  return a.gain + ((b.gain - a.gain) * (t - a.at)) / (b.at - a.at);
}

export interface Span {
  start: number;
  end: number;
}

/**
 * How far a track is ducked at `t`, 0-1. The speech times are known in advance, so the track is
 * already down when the first word starts; a live compressor would react late.
 */
export function duckAmount(t: number, speech: readonly Span[], d: Pick<Ducking, "attack" | "hold" | "release">): number {
  let amount = 0;
  for (const s of speech) {
    const down = d.attack > 0 ? (t - (s.start - d.attack)) / d.attack : t >= s.start ? 1 : 0;
    const held = s.end + d.hold;
    const up = d.release > 0 ? (held + d.release - t) / d.release : t < held ? 1 : 0;
    amount = Math.max(amount, smooth(clamp01(Math.min(down, up))));
  }
  return amount;
}
