/** Timing and readability checks for a cue list, usable before anything is rendered. */
import { markupToPlain, splitTokens } from "../markup";
import { graphemeCount } from "../vietnamese";
import type { Cue, SubtitleRules } from "./types";

export type CueIssueKind = "order" | "overlap" | "gap" | "too-short" | "too-long" | "reading-speed" | "length" | "empty" | "words";
export interface CueIssue {
  cue: number;
  kind: CueIssueKind;
  severity: "error" | "warning";
  message: string;
}

const EPS = 1e-6;

export function checkCues(cues: readonly Cue[], rules: SubtitleRules): CueIssue[] {
  const issues: CueIssue[] = [];
  const add = (cue: number, kind: CueIssueKind, severity: CueIssue["severity"], message: string) =>
    issues.push({ cue, kind, severity, message: `Cue ${cue + 1} (${cues[cue].start.toFixed(2)} s): ${message}` });
  cues.forEach((c, i) => {
    const plain = markupToPlain(c.text);
    const chars = graphemeCount(plain.replace(/\n/g, " "));
    const duration = c.end - c.start;
    if (!plain.trim()) add(i, "empty", "error", "has no text.");
    if (!(duration > 0)) {
      add(i, "order", "error", `ends at ${c.end.toFixed(2)} s, before it starts.`);
      return;
    }
    const next = cues[i + 1];
    if (next && next.start < c.start) add(i, "order", "error", "starts after the next cue.");
    else if (next && next.start < c.end - EPS) add(i, "overlap", "error", `overlaps the next cue by ${(c.end - next.start).toFixed(2)} s.`);
    else if (next && next.start - c.end < rules.minGap - EPS) add(i, "gap", "warning", `only ${(next.start - c.end).toFixed(3)} s before the next cue.`);
    if (duration < rules.minDuration - EPS) add(i, "too-short", "warning", `is on screen for ${duration.toFixed(2)} s (minimum ${rules.minDuration} s).`);
    if (duration > rules.maxDuration + EPS) add(i, "too-long", "warning", `is on screen for ${duration.toFixed(2)} s (maximum ${rules.maxDuration} s).`);
    const cps = chars / duration;
    if (cps > rules.maxCharsPerSecond + 0.05) add(i, "reading-speed", "warning", `needs ${cps.toFixed(1)} characters/s (maximum ${rules.maxCharsPerSecond}).`);
    const limit = rules.maxLines * rules.maxCharsPerLine;
    if (chars > limit) add(i, "length", "warning", `has ${chars} characters (maximum ${limit}).`);
    if (c.words && c.words.length !== splitTokens(c.text).length) add(i, "words", "error", `has ${c.words.length} word timings for ${splitTokens(c.text).length} words.`);
  });
  return issues;
}

export interface ActiveCue {
  cue: Cue;
  index: number;
  /** First frame and first frame after the cue. */
  from: number;
  to: number;
}

export const cueFrames = (cue: Cue, fps: number): { from: number; to: number } => {
  const from = Math.round(cue.start * fps);
  return { from, to: Math.max(from + 1, Math.round(cue.end * fps)) };
};

/** The cue visible at `frame`. If cues overlap, the one that started last wins. */
export function cueAtFrame(cues: readonly Cue[], frame: number, fps: number): ActiveCue | null {
  for (let i = cues.length - 1; i >= 0; i--) {
    const { from, to } = cueFrames(cues[i], fps);
    if (frame >= from && frame < to) return { cue: cues[i], index: i, from, to };
  }
  return null;
}

export type WordState = "past" | "active" | "future";
/** The active word stays active through the silence until the next word starts. */
export const wordState = (words: readonly { start: number }[], index: number, frame: number, fps: number): WordState => {
  const startFrame = (i: number) => (i < words.length ? Math.round(words[i].start * fps) : Infinity);
  if (frame < startFrame(index)) return "future";
  return frame < startFrame(index + 1) ? "active" : "past";
};
