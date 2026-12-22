/** Neutral test music with known beats. A measuring signal, not a composition. */
import { hashRandom } from "../../animation/random";
import type { Pcm } from "../pcm";

export interface SynthOptions {
  bpm: number;
  seconds: number;
  sampleRate?: number;
  /** Time of the first beat. */
  offset?: number;
  /** Late or early by up to this many seconds, per beat, like a human player. */
  swing?: number;
  /** Background noise, linear. */
  noise?: number;
}

/** Kick on every beat, snare on 2 and 4, off-beat hats, and a pad that changes every bar. */
export function synthMusic({ bpm, seconds, sampleRate = 48000, offset = 0, swing = 0, noise = 0 }: SynthOptions): { pcm: Pcm; beats: number[] } {
  const n = Math.round(seconds * sampleRate);
  const left = new Float32Array(n);
  const right = new Float32Array(n);
  const add = (at: number, length: number, pan: number, voice: (t: number, i: number) => number) => {
    const from = Math.round(at * sampleRate);
    for (let i = 0; i < length * sampleRate && from + i < n; i++) {
      if (from + i < 0) continue;
      const v = voice(i / sampleRate, i);
      left[from + i]! += v * (1 - Math.max(0, pan));
      right[from + i]! += v * (1 + Math.min(0, pan));
    }
  };
  const tau = 2 * Math.PI;
  const step = 60 / bpm;
  const beats: number[] = [];
  const chords = [[220, 261.63, 329.63], [174.61, 220, 261.63], [196, 246.94, 293.66], [164.81, 207.65, 246.94]];
  for (let k = 0; offset + k * step < seconds - 0.05; k++) {
    const at = Math.max(0, offset + k * step + swing * (2 * hashRandom("swing", k) - 1));
    beats.push(at);
    add(at, 0.25, 0, (t) => 0.5 * Math.sin(tau * (50 * t + 5 * (1 - Math.exp(-t * 30)))) * Math.exp(-t * 16));
    if (k % 2) add(at, 0.15, 0.2, (t, i) => 0.16 * (2 * hashRandom("snare", k, i) - 1) * Math.exp(-t * 28));
    add(at + step / 2, 0.05, -0.3, (t, i) => 0.07 * (2 * hashRandom("hat", k, i) - 1) * Math.exp(-t * 90));
    if (k % 4 === 0) {
      const bar = 4 * step;
      chords[(k / 4) % 4]!.forEach((f, v) =>
        add(at, bar, (v - 1) * 0.4, (t) => 0.05 * Math.sin(tau * f * t) * Math.min(1, t / 0.3) * Math.min(1, Math.max(0, (bar - t) / 0.3))));
    }
  }
  if (noise) for (let i = 0; i < n; i++) {
    left[i]! += noise * (2 * hashRandom("noise-l", i) - 1);
    right[i]! += noise * (2 * hashRandom("noise-r", i) - 1);
  }
  return { pcm: { sampleRate, channels: [left, right] }, beats };
}
