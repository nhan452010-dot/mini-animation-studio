/**
 * From narration to cues: estimate word timings from a script, or take real ones (TTS alignment,
 * speech recognition), and group the words into readable cues.
 */
import { markupToPlain, splitTokens } from "../markup";
import { bindsToNext, graphemeCount, isNumberWithUnit, normalizeText, pauseAfter } from "../vietnamese";
import type { Cue, SubtitleRules, TimedWord } from "./types";

export interface SpeechEstimate {
  /**
   * Default 3.8, an unhurried narration that stays near 17 characters per second. A studio
   * assumption, to be replaced by real timings once a voice track exists.
   */
  syllablesPerSecond?: number;
  sentencePause?: number;
  clausePause?: number;
  /** Pause at a line break in the script. */
  paragraphPause?: number;
  start?: number;
  /** Scales everything to end exactly this many seconds after `start`. */
  totalDuration?: number;
}

/** Vietnamese is written one syllable per word; digits and formula symbols are read one by one. */
const syllables = (token: string): number => {
  const plain = markupToPlain(token);
  if (token.includes("\\ce{") || token.includes("\\m{")) return Math.max(1, graphemeCount(plain.replace(/[\s()[\].,]/g, "")));
  const digits = plain.match(/\d/g)?.length ?? 0;
  return digits ? Math.max(1, digits * 1.5) : /[\p{L}]/u.test(plain) ? 1 : 0.5;
};

/** Plausible word timings for a script without audio, e.g. for animatics and layout tests. */
export function estimateWordTimings(script: string, o: SpeechEstimate = {}): TimedWord[] {
  const { syllablesPerSecond = 3.8, sentencePause = 0.45, clausePause = 0.2, paragraphPause = 0.7, start = 0, totalDuration } = o;
  const words: TimedWord[] = [];
  let t = 0;
  let pause = 0;
  for (const para of normalizeText(script).split("\n")) {
    const tokens = splitTokens(para);
    if (!tokens.length) continue;
    if (words.length) t += Math.max(pause, paragraphPause);
    pause = 0;
    for (const text of tokens) {
      t += pause;
      const end = t + syllables(text) / syllablesPerSecond;
      words.push({ text, start: t, end });
      t = end;
      const kind = pauseAfter(markupToPlain(text));
      pause = kind === "sentence" ? sentencePause : kind === "clause" ? clausePause : 0;
    }
  }
  const scale = totalDuration !== undefined && t > 0 ? totalDuration / t : 1;
  return words.map((w) => ({ text: w.text, start: start + w.start * scale, end: start + w.end * scale }));
}

export interface BuildCueOptions extends SubtitleRules {
  keepTogether?: readonly string[];
  /** A silence at least this long (s) is a good place to change cue. */
  pauseBreak?: number;
}

const fitsLines = (lengths: number[], a: number, b: number, rules: SubtitleRules): boolean => {
  let lines = 1;
  let len = 0;
  for (let i = a; i < b; i++) {
    const next = len ? len + 1 + lengths[i] : lengths[i];
    if (len && next > rules.maxCharsPerLine) {
      if (++lines > rules.maxLines) return false;
      len = lengths[i];
    } else len = next;
  }
  return true;
};

/**
 * Groups timed words into cues by dynamic programming: cues end at sentences, clauses or pauses
 * where possible, never between a number and its unit, and respect length and duration limits.
 */
export function buildCues(input: readonly TimedWord[], options: BuildCueOptions): Cue[] {
  const words = input.map((w) => ({ ...w, text: normalizeText(w.text).trim() })).filter((w) => w.text);
  words.forEach((w, i) => {
    if (!(w.end >= w.start)) throw new Error(`Word "${w.text}" ends (${w.end}) before it starts (${w.start}).`);
    if (i && w.start < words[i - 1].start) throw new Error(`Word timings are not in order at "${w.text}" (${w.start} s).`);
  });
  const n = words.length;
  if (!n) return [];
  const { pauseBreak = 0.35, keepTogether = [] } = options;
  const plain = words.map((w) => markupToPlain(w.text));
  const lengths = plain.map(graphemeCount);

  const textLength = [0]; // characters before word i, one space per word
  lengths.forEach((l) => textLength.push(textLength[textLength.length - 1] + l + 1));

  // Cost of ending a cue after word i.
  const endCost = plain.map((p, i) => {
    if (i === n - 1) return 0;
    const pause = pauseAfter(p);
    if (pause === "sentence") return 0;
    if (isNumberWithUnit(p, plain[i + 1])) return 200;
    const silence = words[i + 1].start - words[i].end >= pauseBreak;
    if (pause === "clause") return silence ? 1 : 3;
    return (silence ? 3 : 14) + (bindsToNext(p) ? 10 : 0);
  });
  const lower = plain.map((p) => p.toLocaleLowerCase("vi").replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, ""));
  for (const phrase of keepTogether) {
    const parts = normalizeText(phrase).toLocaleLowerCase("vi").split(/\s+/).filter(Boolean);
    for (let i = 0; i + parts.length <= n; i++) if (parts.every((p, k) => lower[i + k] === p)) for (let k = 0; k < parts.length - 1; k++) endCost[i + k] = 200;
  }

  const best = new Array<number>(n + 1).fill(Infinity);
  const from = new Array<number>(n + 1).fill(-1);
  best[0] = 0;
  for (let j = 1; j <= n; j++) {
    let sentencesInside = 0;
    for (let i = j - 1; i >= 0; i--) {
      if (i < j - 1 && pauseAfter(plain[i]) === "sentence") sentencesInside++;
      const single = j - i === 1;
      const duration = words[j - 1].end - words[i].start;
      if (!single && (!fitsLines(lengths, i, j, options) || duration > options.maxDuration)) break;
      // Time the cue may stay on screen, including the silence that follows it.
      const available = (j < n ? words[j].start - options.minGap : Infinity) - words[i].start;
      const short = available < options.minDuration ? 12 : 0;
      const needed = (textLength[j] - textLength[i] - 1) / options.maxCharsPerSecond;
      const rushed = needed > available ? 4 + 40 * (needed / available - 1) : 0;
      const c = best[i] + 2 + endCost[j - 1] + sentencesInside * 9 + short + rushed;
      if (c < best[j]) {
        best[j] = c;
        from[j] = i;
      }
    }
  }
  const ranges: [number, number][] = [];
  for (let j = n; j > 0; j = from[j]) ranges.unshift([from[j], j]);
  const cues = ranges.map(([a, b]): Cue => ({
    start: words[a].start,
    end: words[b - 1].end,
    text: words.slice(a, b).map((w) => w.text).join(" "),
    words: words.slice(a, b),
  }));
  return holdCues(cues, options);
}

/**
 * Extends cue ends into the following silence until they can be read, and closes gaps too short to
 * register as a pause. Starts never move, so subtitles stay in sync with the voice.
 */
export function holdCues(cues: readonly Cue[], rules: SubtitleRules, { linger = 0.25, closeGapsUnder = 0.4 } = {}): Cue[] {
  return cues.map((cue, i) => {
    const limit = i + 1 < cues.length ? cues[i + 1].start - rules.minGap : Infinity;
    const readable = cue.start + graphemeCount(markupToPlain(cue.text)) / rules.maxCharsPerSecond;
    let end = Math.max(cue.end + linger, cue.start + rules.minDuration, readable);
    end = Math.max(cue.end, Math.min(end, cue.start + rules.maxDuration));
    if (limit - end < closeGapsUnder && (limit < end || limit - cue.start <= rules.maxDuration)) end = limit;
    return { ...cue, end };
  });
}

/** Splits an existing cue list's text into estimated word timings, for highlighting imported SRT files. */
export const withEstimatedWords = (cue: Cue): Cue => {
  const words = estimateWordTimings(cue.text.replace(/\n/g, " "), { start: cue.start, totalDuration: cue.end - cue.start });
  return { ...cue, words };
};
