/** Motion driven by music: pure functions of video time and a stored analysis. */
import type { AudioTrack, MusicAnalysis } from "./schema";

/** Beats of the file as they are heard in the video, with start, trim, loop and length of the track applied. */
export function beatsInVideo(track: Pick<AudioTrack, "start" | "trim" | "duration" | "loop">, music: MusicAnalysis, videoEnd: number): number[] {
  const length = music.duration - track.trim;
  const period = track.loop ? length - track.loop.crossfade : Infinity;
  if (period <= 0) throw new Error("The crossfade is as long as the loop.");
  const end = Math.min(videoEnd, track.start + (track.duration ?? Infinity), track.loop ? Infinity : track.start + length);
  const out: number[] = [];
  for (let offset = 0; track.start + offset < end; offset += period) {
    for (const b of music.beats) {
      const t = track.start + offset + b - track.trim;
      // In a crossfade the incoming repetition leads.
      if (b >= track.trim && b - track.trim < period && t < end) out.push(t);
    }
  }
  return out;
}

export interface BeatState {
  /** Beats so far, minus one; -1 before the first. */
  index: number;
  /** 0 on the beat, growing to 1 at the next. 0 before the first beat. */
  phase: number;
  /** Seconds since the last beat (Infinity before the first). */
  since: number;
}

export function beatAt(beats: readonly number[], t: number): BeatState {
  let lo = 0;
  let hi = beats.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (beats[mid]! <= t + 1e-6) lo = mid + 1;
    else hi = mid;
  }
  const index = lo - 1;
  if (index < 0) return { index, phase: 0, since: Infinity };
  const since = Math.max(0, t - beats[index]!);
  const gap = (beats[index + 1] ?? Infinity) - beats[index]!;
  const lastGap = index > 0 ? beats[index]! - beats[index - 1]! : 0.5;
  return { index, phase: Math.min(1, since / (Number.isFinite(gap) ? gap : lastGap)), since };
}

/** 1 on every `every`-th beat (counted from `offset`), falling back with the given half-life in seconds. */
export function beatPulse(beats: readonly number[], t: number, { halfLife = 0.12, every = 1, offset = 0 } = {}): number {
  const { index } = beatAt(beats, t);
  const last = index - ((((index - offset) % every) + every) % every);
  return last < offset || last < 0 ? 0 : 0.5 ** (Math.max(0, t - beats[last]!) / halfLife);
}

/** Moves a cut or an entrance to the nearest beat, if one is within `within` seconds. */
export function snapToBeat(t: number, beats: readonly number[], within = 0.25): number {
  let best = t;
  let distance = within;
  for (const b of beats) {
    if (Math.abs(b - t) <= distance) {
      distance = Math.abs(b - t);
      best = b;
    }
  }
  return best;
}

/** Level of a band at a position in the file, 0-1, interpolated. */
export function bandLevel(music: MusicAnalysis, band: "low" | "mid" | "high", t: number): number {
  const v = music.levels[band];
  const x = t * music.levels.rate;
  if (x < 0 || x > v.length - 1) return 0;
  const i = Math.floor(x);
  return v[i]! + ((v[i + 1] ?? v[i]!) - v[i]!) * (x - i);
}
