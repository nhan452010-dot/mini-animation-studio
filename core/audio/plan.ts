/**
 * Turns narration + mix configuration into clips. node/mixdown.ts renders the plan to a file, the React
 * component plays it in the Studio, checks read it.
 */
import { automationDb, clipFades, dbToGain, duckAmount, fadeGain, type Span } from "./gain";
import {
  NEUTRAL_SOUND,
  type AudioMixConfig,
  type AudioTrack,
  type Ducking,
  type Master,
  type Narration,
  type NarrationLine,
  type SoundIdentity,
  type TrackKind,
} from "./schema";

export type PlacedLine = NarrationLine & { start: number };
/** A narration in which every line has a start. */
export type PlacedNarration = Omit<Narration, "lines"> & { lines: PlacedLine[] };

export function isPlaced(n: Narration): n is PlacedNarration {
  return n.lines.every((l) => l.start !== undefined);
}

/** Lines one after the other, `gap` seconds apart, for tests and videos without a scene timeline. */
export function placeInSequence(n: Narration, { start = 0, gap = 0.4 } = {}): PlacedNarration {
  let t = start;
  return {
    ...n,
    lines: n.lines.map((l) => {
      const at = l.start ?? t;
      t = at + l.duration + gap;
      return { ...l, start: at };
    }),
  };
}

/** Word timings in video time and in time order, ready for buildCues() of core/typography. */
export const narrationWords = (n: PlacedNarration) =>
  n.lines.flatMap((l) => l.words.map((w) => ({ text: w.text, start: l.start + w.start, end: l.start + w.end }))).sort((a, b) => a.start - b.start);

/** When the narrator speaks, in video time. Pauses shorter than `bridge` count as speech. */
export function speechSpans(n: PlacedNarration, bridge = 0.3): Span[] {
  const raw = n.lines
    .flatMap((l) => (l.words.length ? l.words.map((w) => ({ start: l.start + w.start, end: l.start + w.end })) : [{ start: l.start, end: l.start + l.duration }]))
    .sort((a, b) => a.start - b.start);
  const spans: Span[] = [];
  for (const s of raw) {
    const last = spans[spans.length - 1];
    if (last && s.start - last.end < bridge) last.end = Math.max(last.end, s.end);
    else spans.push({ ...s });
  }
  return spans;
}

export interface AudioClip {
  /** Track or line id; repetitions of a loop get "#2", "#3", … */
  id: string;
  kind: TrackKind | "narration";
  file: string;
  /** Exact start and length in seconds, cut at the end of the video. */
  start: number;
  duration: number;
  /** The same on the frame grid, for playback inside a composition. */
  from: number;
  frames: number;
  /** Seconds skipped at the start of the file. */
  trim: number;
  /** Linear gain, `t` seconds after the start of the clip. */
  gainAt: (t: number) => number;
}

export interface AudioIssue {
  id: string;
  severity: "error" | "warning";
  message: string;
}

export interface AudioPlan {
  clips: AudioClip[];
  issues: AudioIssue[];
  master: Master;
}

export interface PlanOptions {
  fps: number;
  durationInFrames: number;
  identity?: SoundIdentity;
}

const EMPTY: PlacedNarration = { version: 1, language: "vi", lines: [] };

export function planAudio(mix: AudioMixConfig, narration: PlacedNarration = EMPTY, o: PlanOptions): AudioPlan {
  const { fps, durationInFrames, identity = NEUTRAL_SOUND } = o;
  const videoEnd = durationInFrames / fps;
  const issues: AudioIssue[] = [];
  const add = (id: string, severity: AudioIssue["severity"], message: string) => issues.push({ id, severity, message });
  const ducking: Ducking = { ...identity.ducking, ...mix.ducking };
  const master: Master = { ...identity.master, ...mix.master };
  // In a pause too short for the music to come back up and down again, it stays down.
  const speech = speechSpans(narration, ducking.hold + ducking.release + ducking.attack);
  const clips: AudioClip[] = [];

  /** dB from the measured loudness to the wanted level. Unmeasured files play as they are. */
  const levelDb = (id: string, source: AudioTrack["source"], level: number, gain: number): number => {
    if (source?.lufs == null) {
      add(id, "warning", "Loudness not measured, so the file plays at its own level. Run `npm run audio -- measure`.");
      return gain;
    }
    return level - source.lufs + gain;
  };

  const push = (clip: Pick<AudioClip, "id" | "kind" | "file" | "trim">, start: number, length: number, gainAt: AudioClip["gainAt"]) => {
    const duration = Math.min(length, videoEnd - start);
    const from = Math.round(start * fps);
    const frames = Math.min(Math.ceil(duration * fps - 1e-6), durationInFrames - from);
    if (frames > 0) clips.push({ ...clip, start, duration, from, frames, gainAt });
  };

  const lines = [...narration.lines].sort((a, b) => a.start - b.start);
  lines.forEach((line, i) => {
    const end = line.start + line.duration;
    const next = lines[i + 1];
    if (next && next.start < end - 0.02) add(line.id, "warning", `Overlaps line "${next.id}" by ${(end - next.start).toFixed(2)} s.`);
    if (end > videoEnd + 1 / fps) add(line.id, "error", `Ends at ${end.toFixed(2)} s, after the video (${videoEnd.toFixed(2)} s).`);
    if (!line.file) return;
    const gain = dbToGain(levelDb(line.id, line.source, mix.narration.level ?? identity.levels.narration, mix.narration.gain));
    push({ id: line.id, kind: "narration", file: line.file, trim: line.trim }, line.start, line.duration, () => gain);
  });

  for (const t of mix.tracks) {
    if (t.start >= videoEnd) {
      add(t.id, "error", `Starts at ${t.start} s, after the video (${videoEnd.toFixed(2)} s).`);
      continue;
    }
    if (t.loop && !t.source) {
      add(t.id, "error", "A looped track needs the length of its file. Run `npm run audio -- measure`.");
      continue;
    }
    if (t.loop && t.source && t.source.duration - t.trim <= t.loop.crossfade) {
      add(t.id, "error", "The crossfade is as long as the loop.");
      continue;
    }
    const base = levelDb(t.id, t.source, t.level ?? identity.levels[t.kind], t.gain);
    const fileLength = t.source ? t.source.duration - t.trim : undefined;
    const available = t.loop ? Infinity : (fileLength ?? Infinity);
    if (t.duration && t.duration > available + 1 / fps) add(t.id, "warning", `Asks for ${t.duration} s but the file has ${available.toFixed(2)} s left. Use loop, or shorten it.`);
    const length = Math.min(t.duration ?? Infinity, available, videoEnd - t.start);
    const duck = t.duck ?? identity.duckedKinds.includes(t.kind);
    const duckDb = duck === false ? 0 : duck === true ? ducking.amount : duck;
    /** Everything except the loop crossfade; `s` counts from the start of the track. */
    const gain = (s: number) =>
      dbToGain(base + automationDb(t.start + s, t.automation) - (duckDb ? duckDb * duckAmount(t.start + s, speech, ducking) : 0)) *
      clipFades(s, length, t.fadeIn, t.fadeOut);
    const common = { kind: t.kind, file: t.file, trim: t.trim };
    if (!t.loop || fileLength === undefined) {
      push({ ...common, id: t.id }, t.start, length, gain);
      continue;
    }
    const { crossfade } = t.loop;
    const period = fileLength - crossfade;
    for (let k = 0; k * period < length - 1e-6; k++) {
      const offset = k * period; // from the exact time, so rounding to frames never accumulates
      push({ ...common, id: k ? `${t.id}#${k + 1}` : t.id }, t.start + offset, Math.min(fileLength, length - offset), (s) => {
        const enter = k && crossfade ? fadeGain(s / crossfade, "equal-power") : 1;
        const leave = crossfade ? fadeGain((fileLength - s) / crossfade, "equal-power") : 1;
        return gain(offset + s) * enter * leave;
      });
    }
  }
  return { clips, issues, master };
}
