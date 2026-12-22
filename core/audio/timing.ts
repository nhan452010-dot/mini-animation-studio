/**
 * Word timings for a script, from whatever a recording comes with: character times of a speech
 * synthesizer, the words of a speech recognizer, or nothing but the audio itself. The words returned
 * are always those of the script, so subtitles show what was written, not what was heard.
 */
import { estimateWordTimings } from "../typography/subtitles/build";
import type { TimedWord } from "../typography/subtitles/types";
import { markupToPlain, splitTokens } from "../typography/markup";
import { normalizeText, pauseAfter } from "../typography/vietnamese";
import type { Span } from "./gain";

const plainWord = (s: string) => normalizeText(markupToPlain(s)).toLocaleLowerCase("vi").replace(/[^\p{L}\p{N}]/gu, "");
/** Without tone and vowel marks: a recognizer that hears the wrong tone still marks the right place. */
const bare = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
/** Relative speaking time of each token. */
const weights = (tokens: readonly string[]) => tokens.map((t) => {
  const [w] = estimateWordTimings(t);
  return w ? w.end - w.start : 0.1;
});
const tokensOf = (script: string) => normalizeText(script).split("\n").flatMap((p) => splitTokens(p));

/** Divides a span between tokens by their speaking time. */
function spread(tokens: readonly string[], start: number, end: number): TimedWord[] {
  const w = weights(tokens);
  const total = w.reduce((a, b) => a + b, 0);
  let t = start;
  return tokens.map((text, i) => {
    const from = t;
    t = i === tokens.length - 1 ? end : t + ((end - start) * w[i]!) / total;
    return { text, start: from, end: t };
  });
}

// Synthesizer timings -------------------------------------------------------------------------------

/** `alignment` of the ElevenLabs "with timestamps" endpoints. */
export interface CharacterAlignment {
  characters: string[];
  character_start_times_seconds: number[];
  character_end_times_seconds: number[];
}

/** Joins character times to the words that were spoken. */
export function wordsFromCharacters(a: CharacterAlignment): TimedWord[] {
  const { characters: c, character_start_times_seconds: from, character_end_times_seconds: to } = a;
  if (c.length !== from.length || c.length !== to.length) throw new Error(`Character alignment is incomplete: ${c.length} characters, ${from.length} starts, ${to.length} ends.`);
  const words: TimedWord[] = [];
  let open = false;
  c.forEach((ch, i) => {
    if (!ch.trim()) {
      open = false;
      return;
    }
    const last = words[words.length - 1];
    if (open && last) {
      last.text += ch;
      last.end = to[i]!;
    } else words.push({ text: ch, start: from[i]!, end: to[i]! });
    open = true;
  });
  return words.map((w) => ({ ...w, text: normalizeText(w.text) }));
}

// Recognizer output ---------------------------------------------------------------------------------

/** Reads the words of a Whisper JSON file or an ElevenLabs speech-to-text response. */
export function wordsFromTranscript(json: unknown): TimedWord[] {
  type Raw = { word?: unknown; text?: unknown; start?: unknown; end?: unknown; type?: unknown };
  const o = json as { words?: Raw[]; segments?: { words?: Raw[] }[] } | null;
  const raw = o?.words ?? o?.segments?.flatMap((s) => s.words ?? []);
  if (!raw?.length) throw new Error("No word timings in this transcript. Whisper needs word_timestamps=True.");
  return raw
    .filter((w) => w.type === undefined || w.type === "word")
    .map((w) => ({ text: String(w.word ?? w.text ?? "").trim(), start: Number(w.start), end: Number(w.end) }))
    .filter((w) => w.text && Number.isFinite(w.start) && Number.isFinite(w.end));
}

export interface ScriptAlignment {
  words: TimedWord[];
  /** Share of script words found in the recording, 0-1. Low: wrong file, or the voice left the script. */
  matched: number;
}

/**
 * Gives every script token the time at which it was heard. Tokens that were not recognized, or that
 * are spoken as several words ("\ce{CO2}", "2026"), share the time between their neighbours.
 */
export function alignScript(script: string, heard: readonly TimedWord[]): ScriptAlignment {
  const tokens = tokensOf(script);
  if (!tokens.length || !heard.length) throw new Error("Cannot align an empty script or recording.");
  const a = tokens.map(plainWord);
  const b = heard.map((w) => plainWord(w.text));
  const n = a.length;
  const m = b.length;
  const similar = (i: number, j: number) => (!a[i] || !b[j] ? 0 : a[i] === b[j] ? 2 : bare(a[i]!) === bare(b[j]!) ? 1.5 : 0);

  // Longest common subsequence, exact words first.
  const best = Array.from({ length: n + 1 }, () => new Float64Array(m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--) {
      const s = similar(i, j);
      best[i]![j] = Math.max(best[i + 1]![j]!, best[i]![j + 1]!, s ? s + best[i + 1]![j + 1]! : 0);
    }
  const partner = new Array<number>(n).fill(-1);
  for (let i = 0, j = 0; i < n && j < m; ) {
    const s = similar(i, j);
    if (s && best[i]![j] === s + best[i + 1]![j + 1]!) partner[i++] = j++;
    else if (best[i + 1]![j]! >= best[i]![j + 1]!) i++;
    else j++;
  }

  const words: TimedWord[] = [];
  for (let i = 0; i < n; ) {
    if (partner[i]! >= 0) {
      const w = heard[partner[i]!]!;
      words.push({ text: tokens[i]!, start: w.start, end: w.end });
      i++;
      continue;
    }
    let to = i;
    while (to < n && partner[to]! < 0) to++;
    // The heard words between the matched neighbours, or the gap itself if there are none.
    const before = i ? partner[i - 1]! : -1;
    const after = to < n ? partner[to]! : m;
    const start = before + 1 < after ? heard[before + 1]!.start : before >= 0 ? heard[before]!.end : heard[0]!.start;
    const end = before + 1 < after ? heard[after - 1]!.end : after < m ? heard[after]!.start : heard[m - 1]!.end;
    words.push(...spread(tokens.slice(i, to), start, Math.max(start, end)));
    i = to;
  }
  return { words, matched: partner.filter((p) => p >= 0).length / n };
}

// Audio only ----------------------------------------------------------------------------------------

/**
 * Fits the script to the stretches of speech in the recording. Each stretch gets a run of tokens
 * whose speaking time matches it, preferably ending at punctuation.
 */
export function alignToSpeech(script: string, speech: readonly Span[]): TimedWord[] {
  const tokens = tokensOf(script);
  const n = tokens.length;
  if (!n || !speech.length) throw new Error("Cannot align an empty script or a silent recording.");
  // More stretches than words: join the closest ones.
  const spans = speech.map((s) => ({ ...s }));
  while (spans.length > n) {
    let k = 1;
    for (let i = 2; i < spans.length; i++) if (spans[i]!.start - spans[i - 1]!.end < spans[k]!.start - spans[k - 1]!.end) k = i;
    spans[k - 1]!.end = spans[k]!.end;
    spans.splice(k, 1);
  }
  const w = weights(tokens);
  const before = [0];
  w.forEach((v) => before.push(before[before.length - 1]! + v));
  const scale = spans.reduce((s, x) => s + x.end - x.start, 0) / before[n]!;
  const breakCost = tokens.map((t) => {
    const kind = pauseAfter(markupToPlain(t));
    return kind === "sentence" ? 0 : kind === "clause" ? 0.02 : 0.35;
  });
  // A sentence end inside a stretch means the voice did not pause there: possible, but unlikely.
  const skipped = [0];
  tokens.forEach((t, i) => skipped.push(skipped[i]! + (i < n - 1 && pauseAfter(markupToPlain(t)) === "sentence" ? 0.3 : 0)));

  const k = spans.length;
  const best = Array.from({ length: k + 1 }, () => new Float64Array(n + 1).fill(Infinity));
  const from = Array.from({ length: k + 1 }, () => new Int32Array(n + 1));
  best[0]![0] = 0;
  for (let s = 1; s <= k; s++) {
    const length = spans[s - 1]!.end - spans[s - 1]!.start;
    for (let j = s; j <= n - (k - s); j++)
      for (let i = s - 1; i < j; i++) {
        const miss = (before[j]! - before[i]!) * scale - length;
        const c = best[s - 1]![i]! + miss * miss + (j < n ? breakCost[j - 1]! : 0) + skipped[j - 1]! - skipped[i]!;
        if (c < best[s]![j]!) {
          best[s]![j] = c;
          from[s]![j] = i;
        }
      }
  }
  const words: TimedWord[][] = [];
  for (let s = k, j = n; s > 0; j = from[s]![j]!, s--) words.unshift(spread(tokens.slice(from[s]![j]!, j), spans[s - 1]!.start, spans[s - 1]!.end));
  return words.flat();
}

/**
 * Corrects recognized word edges with the audio: a word next to a pause starts or ends where the
 * sound does. Small differences are left alone: the detector itself hears a soft first consonant late.
 */
export function snapToSpeech(words: readonly TimedWord[], speech: readonly Span[], { above = 0.1, within = 0.4 } = {}): TimedWord[] {
  const out = words.map((w) => ({ ...w }));
  const off = (a: number, b: number) => Math.abs(a - b) > above && Math.abs(a - b) <= within;
  const middle = (w: TimedWord) => (w.start + w.end) / 2;
  speech.forEach((s, k) => {
    const left = k ? (speech[k - 1]!.end + s.start) / 2 : -Infinity;
    const right = k + 1 < speech.length ? (s.end + speech[k + 1]!.start) / 2 : Infinity;
    const inside = out.filter((w) => middle(w) >= left && middle(w) < right);
    const first = inside[0];
    const last = inside[inside.length - 1];
    if (first && off(first.start, s.start) && s.start < first.end) first.start = s.start;
    if (last && off(last.end, s.end) && s.end > last.start) last.end = s.end;
  });
  return out;
}
