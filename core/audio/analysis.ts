/** Signal analysis on decoded mono audio: speech spans, frequency band levels, tempo and beats. */
import type { Span } from "./gain";
import type { MusicAnalysis } from "./schema";

// Speech and silence --------------------------------------------------------------------------------

export interface SpeechDetection {
  /** A pause shorter than this is part of speech (stop consonants, short breaths). */
  minPause?: number;
  /** Sound shorter than this is noise. */
  minSpeech?: number;
  /** dB below the loud parts that still counts as sound. */
  range?: number;
}

/** Finds where sound is, relative to how loud the recording itself is. */
export function detectSpeech(x: Float32Array, sampleRate: number, { minPause = 0.12, minSpeech = 0.05, range = 35 }: SpeechDetection = {}): Span[] {
  const hop = Math.round(sampleRate * 0.005);
  const db: number[] = [];
  for (let i = 0; i + hop <= x.length; i += hop) {
    let sum = 0;
    for (let k = i; k < i + hop; k++) sum += x[k]! * x[k]!;
    db.push(10 * Math.log10(sum / hop + 1e-12));
  }
  if (!db.length) return [];
  const loud = [...db].sort((a, b) => a - b)[Math.floor(db.length * 0.95)]!;
  const threshold = Math.max(loud - range, -70);
  const spans: Span[] = [];
  const step = hop / sampleRate;
  db.forEach((v, i) => {
    if (v < threshold) return;
    const last = spans[spans.length - 1];
    if (last && i * step - last.end < minPause) last.end = (i + 1) * step;
    else spans.push({ start: i * step, end: (i + 1) * step });
  });
  return spans.filter((s) => s.end - s.start >= minSpeech);
}

// Spectrum ------------------------------------------------------------------------------------------

/** In-place radix-2 FFT. */
function fft(re: Float64Array, im: Float64Array): void {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      [re[i], re[j]] = [re[j]!, re[i]!];
      [im[i], im[j]] = [im[j]!, im[i]!];
    }
  }
  for (let size = 2; size <= n; size *= 2) {
    const half = size / 2;
    const angle = (-2 * Math.PI) / size;
    for (let k = 0; k < half; k++) {
      const c = Math.cos(angle * k);
      const s = Math.sin(angle * k);
      for (let i = k; i < n; i += size) {
        const r = re[i + half]! * c - im[i + half]! * s;
        const m = re[i + half]! * s + im[i + half]! * c;
        re[i + half] = re[i]! - r;
        im[i + half] = im[i]! - m;
        re[i]! += r;
        im[i]! += m;
      }
    }
  }
}

/** Calls `visit` with the power spectrum of each window; window k is centred on sample k * hop. */
function spectra(x: Float32Array, size: number, hop: number, visit: (power: Float64Array, k: number) => void): number {
  const window = Float64Array.from({ length: size }, (_, i) => 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / size));
  const re = new Float64Array(size);
  const im = new Float64Array(size);
  const power = new Float64Array(size / 2);
  const count = Math.ceil(x.length / hop);
  for (let k = 0; k < count; k++) {
    for (let i = 0; i < size; i++) {
      re[i] = (x[k * hop - size / 2 + i] ?? 0) * window[i]!;
      im[i] = 0;
    }
    fft(re, im);
    for (let i = 0; i < size / 2; i++) power[i] = (re[i]! ** 2 + im[i]! ** 2) / size;
    visit(power, k);
  }
  return count;
}

const BANDS = { low: [30, 200], mid: [200, 2000], high: [2000, 10000] } as const;

/** Level per band and time step, 0-1 over the loudest 40 dB of each band, for motion driven by music. */
export function bandLevels(x: Float32Array, sampleRate: number, rate = 60): MusicAnalysis["levels"] {
  const size = 2048;
  const hop = sampleRate / rate;
  if (!Number.isInteger(hop)) throw new Error(`The sample rate ${sampleRate} is not a multiple of ${rate}.`);
  const names = ["low", "mid", "high"] as const;
  const db: Record<(typeof names)[number], number[]> = { low: [], mid: [], high: [] };
  spectra(x, size, hop, (power) => {
    for (const name of names) {
      const [from, to] = BANDS[name].map((f) => Math.min(size / 2, Math.round((f * size) / sampleRate)));
      let sum = 0;
      for (let i = from!; i < to!; i++) sum += power[i]!;
      db[name].push(10 * Math.log10(sum + 1e-12));
    }
  });
  const normalize = (v: number[]) => {
    const top = v.reduce((a, b) => Math.max(a, b), -Infinity);
    return v.map((d) => (top < -90 ? 0 : Math.round(Math.max(0, 1 + (d - top) / 40) * 1000) / 1000));
  };
  return { rate, low: normalize(db.low), mid: normalize(db.mid), high: normalize(db.high) };
}

// Beats ---------------------------------------------------------------------------------------------

const ONSET_HOP = 128;
const ONSET_SIZE = 1024;

/** How much new energy arrives at each step: the summed rise of 24 log-spaced bands. */
function onsetStrength(x: Float32Array, sampleRate: number): Float64Array {
  const bands = 24;
  const edges = Array.from({ length: bands + 1 }, (_, i) => Math.round((40 * (9000 / 40) ** (i / bands) * ONSET_SIZE) / sampleRate));
  const rows: Float64Array[] = [];
  spectra(x, ONSET_SIZE, ONSET_HOP, (power) => {
    const row = new Float64Array(bands);
    for (let b = 0; b < bands; b++) {
      let sum = 0;
      const to = Math.max(edges[b]! + 1, edges[b + 1]!);
      for (let i = edges[b]!; i < to; i++) sum += power[i]!;
      row[b] = Math.log10(1 + 1000 * (sum / (to - edges[b]!)));
    }
    rows.push(row);
  });
  const lag = 3; // compares with ~17 ms earlier, so soft attacks count too
  const raw = Float64Array.from(rows, (row, k) => {
    if (k < lag) return 0;
    let sum = 0;
    for (let b = 0; b < bands; b++) sum += Math.max(0, row[b]! - rows[k - lag]![b]!);
    return sum;
  });
  // Remove the slow trend, then scale to unit deviation.
  const w = Math.round((0.4 * sampleRate) / ONSET_HOP);
  const prefix = new Float64Array(raw.length + 1);
  raw.forEach((v, i) => (prefix[i + 1] = prefix[i]! + v));
  const flat = raw.map((v, i) => {
    const a = Math.max(0, i - w);
    const b = Math.min(raw.length, i + w + 1);
    return Math.max(0, v - (prefix[b]! - prefix[a]!) / (b - a));
  });
  const deviation = Math.sqrt(flat.reduce((s, v) => s + v * v, 0) / Math.max(1, flat.length));
  return deviation > 1e-6 ? flat.map((v) => v / deviation) : flat;
}

export interface BeatOptions {
  /** Tempo to prefer when several fit (half, double). A musical hint, not a limit. */
  aroundBpm?: number;
  minBpm?: number;
  maxBpm?: number;
}

export type Beats = Pick<MusicAnalysis, "bpm" | "confidence" | "beats">;

/**
 * Tempo from the autocorrelation of the onset strength, then the beat sequence that best follows
 * strong onsets at that tempo by dynamic programming (Ellis, "Beat Tracking by Dynamic Programming",
 * 2007). Works for music with a steady pulse; check `confidence` before driving motion with it.
 */
export function detectBeats(x: Float32Array, sampleRate: number, { aroundBpm = 115, minBpm = 60, maxBpm = 190 }: BeatOptions = {}): Beats {
  const none: Beats = { bpm: null, confidence: 0, beats: [] };
  // Silence in front, so that a beat on the very first sample has something to rise from.
  const lead = 64;
  const padded = new Float32Array(x.length + lead * ONSET_HOP);
  padded.set(x, lead * ONSET_HOP);
  const onset = onsetStrength(padded, sampleRate);
  const rate = sampleRate / ONSET_HOP;
  const n = onset.length;
  if (n < rate * 2 || onset.every((v) => v < 1e-6)) return none;

  const correlation = (lag: number) => {
    let sum = 0;
    for (let i = lag; i < n; i++) sum += onset[i]! * onset[i - lag]!;
    return sum / (n - lag);
  };
  const shortest = Math.floor((60 / maxBpm) * rate);
  const longest = Math.min(Math.ceil((60 / minBpm) * rate), Math.floor(n / 2));
  const score = (lag: number) => {
    // A true beat period also repeats at two and four times its length.
    const c = correlation(lag) + 0.5 * correlation(Math.min(n - 1, 2 * lag)) + 0.25 * correlation(Math.min(n - 1, 4 * lag));
    return c * Math.exp(-0.5 * (Math.log2((60 * rate) / lag / aroundBpm) / 0.9) ** 2);
  };
  let period = shortest;
  for (let lag = shortest; lag <= longest; lag++) if (score(lag) > score(period)) period = lag;

  // Smoothed so that a beat slightly off the grid still counts.
  const soft = onset.map((_, i) => 0.25 * (onset[i - 1] ?? 0) + 0.5 * onset[i]! + 0.25 * (onset[i + 1] ?? 0));
  const best = new Float64Array(n);
  const from = new Int32Array(n).fill(-1);
  const tightness = 100;
  for (let i = 0; i < n; i++) {
    let top = 0;
    for (let j = Math.max(0, i - 2 * period); j <= i - Math.floor(period / 2); j++) {
      const v = best[j]! - tightness * Math.log((i - j) / period) ** 2;
      if (v > top) {
        top = v;
        from[i] = j;
      }
    }
    best[i] = soft[i]! + top;
  }
  let end = n - 1;
  for (let i = Math.max(0, n - 1 - Math.round(1.5 * period)); i < n; i++) if (best[i]! > best[end]!) end = i;
  const at: number[] = [];
  for (let i = end; i >= 0; i = from[i]!) at.unshift(i);
  // Beats before the music starts or after it ends have no onset to stand on.
  const typical = [...at].map((i) => soft[i]!).sort((a, b) => a - b)[Math.floor(at.length / 2)] ?? 0;
  while (at.length && soft[at[0]!]! < 0.2 * typical) at.shift();
  while (at.length && soft[at[at.length - 1]!]! < 0.2 * typical) at.pop();
  if (at.length < 4) return none;

  // Tempo from the beats themselves: finer than one autocorrelation step.
  const gaps = at.slice(1).map((v, i) => v - at[i]!).sort((a, b) => a - b);
  const median = gaps[Math.floor(gaps.length / 2)]!;
  const steady = gaps.filter((g) => Math.abs(g / median - 1) < 0.1);
  const bpm = (60 * rate) / (steady.reduce((a, b) => a + b, 0) / steady.length);

  // Confidence: how well the onsets repeat after one beat, allowing 25 ms of human looseness.
  const loose = Math.round(0.025 * rate);
  const blurred = onset.map((_, i) => {
    let sum = 0;
    for (let d = -loose; d <= loose; d++) sum += (onset[i + d] ?? 0) * (1 - Math.abs(d) / (loose + 1));
    return sum;
  });
  const mean = blurred.reduce((a, b) => a + b, 0) / n;
  const covariance = (lag: number) => {
    let sum = 0;
    for (let i = lag; i < n; i++) sum += (blurred[i]! - mean) * (blurred[i - lag]! - mean);
    return sum / (n - lag);
  };
  const repeat = Math.max(0, covariance(Math.round((60 * rate) / bpm)) / covariance(0));
  const round = (v: number, d: number) => Math.round(v * 10 ** d) / 10 ** d;
  return { bpm: round(bpm, 2), confidence: round(Math.min(1, repeat), 2), beats: at.map((i) => round(Math.max(0, (i - lead) / rate), 3)) };
}
