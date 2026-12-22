/** True-peak measurement and look-ahead limiting on decoded audio. */
import type { Pcm } from "./pcm";

/** Three fractional-delay filters (1/4, 2/4, 3/4 sample), windowed sinc: 4x oversampling as in ITU-R BS.1770. */
const TAPS = 16;
const PHASES = [0.25, 0.5, 0.75].map((frac) => {
  const h = Array.from({ length: TAPS }, (_, k) => {
    const x = k - (TAPS / 2 - 1) - frac;
    const window = 0.5 + 0.5 * Math.cos((2 * Math.PI * x) / (TAPS + 1));
    return (Math.sin(Math.PI * x) / (Math.PI * x)) * window;
  });
  const sum = h.reduce((a, b) => a + b, 0);
  return h.map((v) => v / sum);
});

/** Largest magnitude at and just after each sample, over all channels, including between samples. */
export function truePeaks(pcm: Pcm): Float32Array {
  const n = pcm.channels[0]?.length ?? 0;
  const out = new Float32Array(n);
  for (const x of pcm.channels) {
    for (let i = 0; i < n; i++) {
      let peak = Math.abs(x[i]!);
      // Between two quiet neighbours nothing can overshoot enough to matter.
      if (peak > 0.05 || Math.abs(x[i + 1] ?? 0) > 0.05) {
        for (const h of PHASES) {
          let v = 0;
          for (let k = 0; k < TAPS; k++) v += h[k]! * (x[i + k - (TAPS / 2 - 1)] ?? 0);
          peak = Math.max(peak, Math.abs(v));
        }
      }
      if (peak > out[i]!) out[i] = peak;
    }
  }
  return out;
}

export interface LimitResult {
  pcm: Pcm;
  /** Largest reduction, dB (0 = the limiter did nothing). */
  maxReductionDb: number;
}

/**
 * Applies `gain`, then keeps the true peak at or below `ceiling` (linear). The gain is already down
 * when a peak arrives and recovers over `release` seconds, the same for all channels so the stereo
 * image does not move.
 */
export function limit(pcm: Pcm, gain: number, ceiling: number, { lookahead = 0.005, release = 0.12 } = {}): LimitResult {
  const { sampleRate } = pcm;
  const peaks = truePeaks(pcm);
  const n = peaks.length;
  const L = Math.max(1, Math.round(lookahead * sampleRate));
  const recover = 1 - Math.exp(-1 / (release * sampleRate));

  // Lowest gain needed within the next L samples (monotonic queue), with a slow recovery.
  const held = new Float32Array(n);
  const queue = new Int32Array(n);
  let head = 0;
  let tail = 0;
  const need = (i: number) => (peaks[i]! * gain > ceiling ? ceiling / (peaks[i]! * gain) : 1);
  let g = 1;
  let next = 0;
  for (let i = 0; i < n; i++) {
    for (; next < n && next <= i + L; next++) {
      const v = need(next);
      while (tail > head && need(queue[tail - 1]!) >= v) tail--;
      queue[tail++] = next;
    }
    while (queue[head]! < i) head++;
    const target = need(queue[head]!);
    g = target < g ? target : g + (target - g) * recover;
    held[i] = g;
  }

  // Averaging over the last L samples turns the steps into ramps that end when the peak arrives.
  const channels = pcm.channels.map(() => new Float32Array(n));
  // As if the first gain had always applied: a peak in the first L samples has no time to ramp down.
  const before = held[0] ?? 1;
  let sum = L * before;
  let lowest = 1;
  for (let i = 0; i < n; i++) {
    sum += held[i]! - (i >= L ? held[i - L]! : before);
    const applied = Math.min(1, sum / L);
    if (applied < lowest) lowest = applied;
    for (let c = 0; c < channels.length; c++) channels[c]![i] = pcm.channels[c]![i]! * gain * applied;
  }
  return { pcm: { sampleRate, channels }, maxReductionDb: -20 * Math.log10(lowest) };
}
