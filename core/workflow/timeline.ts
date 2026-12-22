/**
 * One timeline for the whole video, computed from the storyboard and the narration. Compositions,
 * subtitles, audio and technical QA all read it, so a re-recorded line moves everything after it.
 */
import type { PlacedNarration } from "../audio/plan";
import type { Narration, NarrationLine } from "../audio/schema";
import { buildCues, estimateWordTimings, holdCues } from "../typography/subtitles/build";
import type { Cue, SubtitleRules, TimedWord } from "../typography/subtitles/types";
import type { QaContextInput } from "../qa/config";
import { marginSafeArea, type SafeArea } from "../render/formats";
import type { Script, Storyboard, StoryboardScene, VideoProject, WorkflowIssue } from "./schemas";

/**
 * What the timeline needs from a line of narration.json. `start` is set only for one continuous
 * recording; normally the timeline places the lines.
 */
export type LineTiming = Pick<NarrationLine, "id" | "start" | "duration" | "words" | "timing">;

export interface TimelineLine {
  id: string;
  sceneId: string;
  /** Seconds in the video. */
  start: number;
  end: number;
  words: TimedWord[];
  estimated: boolean;
}
export interface TimelineScene {
  id: string;
  index: number;
  /** Frames in the video. */
  from: number;
  durationInFrames: number;
  /** Frames shared with the end of the previous scene. */
  transitionFrames: number;
  lines: TimelineLine[];
}
export interface ProjectTimeline {
  fps: number;
  durationInFrames: number;
  scenes: TimelineScene[];
  lines: TimelineLine[];
  narration: "none" | "estimated" | "measured" | "mixed";
  issues: WorkflowIssue[];
}

const EPS = 1e-6;
/** Allowed distance from the target length. */
export const DURATION_TOLERANCE = { seconds: 1, ratio: 0.05 };
const r2 = (n: number) => Math.round(n * 100) / 100;

export interface TimelineInput {
  project: Pick<VideoProject, "fps" | "durationSeconds">;
  script: Pick<Script, "lines">;
  storyboard: Storyboard;
  narration?: readonly LineTiming[];
}

export function buildTimeline({ project, script, storyboard, narration = [] }: TimelineInput): ProjectTimeline {
  const { fps } = project;
  const issues: WorkflowIssue[] = [];
  const add = (level: WorkflowIssue["level"], message: string, file = "storyboard.json") => issues.push({ level, step: file === "script.json" ? "script" : "storyboard", file, message });
  const text = new Map(script.lines.map((l) => [l.id, l.text]));
  const measured = new Map(narration.map((n) => [n.id, n]));

  const timed = (scene: StoryboardScene) =>
    scene.lines.flatMap((id) => {
      const source = text.get(id);
      if (source === undefined) {
        add("error", `Scene "${scene.id}" uses line "${id}", which is not in the script.`);
        return [];
      }
      const real = measured.get(id);
      if (real) {
        const words = real.words.length ? real.words : estimateWordTimings(source, { totalDuration: real.duration });
        return [{ id, start: real.start, duration: real.duration, words, estimated: real.timing === "estimated" }];
      }
      const words = estimateWordTimings(source);
      return [{ id, start: undefined, duration: words.at(-1)?.end ?? 0, words, estimated: true }];
    });

  const content = storyboard.scenes.map(timed);
  const scenes: TimelineScene[] = [];
  let end = 0; // frame after the last scene so far
  storyboard.scenes.forEach((scene, index) => {
    const { leadIn, gap, tail, seconds } = scene.timing;
    const transitionFrames = Math.round(scene.transition.seconds * fps);
    const from = end - transitionFrames;
    const previous = scenes.at(-1);
    if (previous && from <= previous.from) add("error", `The transition into "${scene.id}" is longer than scene "${previous.id}".`);

    let cursor = from / fps + leadIn;
    const lines = content[index]!.map((l): TimelineLine => {
      const start = l.start ?? cursor;
      if (start < from / fps - EPS) add("error", `Line "${l.id}" starts at ${r2(start)} s, before its scene "${scene.id}" (${r2(from / fps)} s).`);
      const line = { id: l.id, sceneId: scene.id, start, end: start + l.duration, estimated: l.estimated, words: l.words.map((w) => ({ ...w, start: w.start + start, end: w.end + start })) };
      cursor = line.end + gap;
      return line;
    });

    const spoken = lines.at(-1)?.end;
    let stop: number;
    if (seconds !== undefined) {
      stop = from / fps + seconds;
      if (spoken !== undefined && spoken > stop + EPS) add("error", `Scene "${scene.id}" is fixed at ${seconds} s, but its narration needs ${r2(spoken - from / fps)} s.`);
    } else {
      stop = (spoken ?? cursor) + tail;
      // In one continuous recording the next line's start is given: this scene fills the silence before it.
      const next = storyboard.scenes[index + 1];
      const nextStart = content[index + 1]?.[0]?.start;
      if (next && nextStart !== undefined && spoken !== undefined) {
        const silence = nextStart - spoken;
        stop = nextStart - Math.min(next.timing.leadIn, Math.max(0, silence) / 2) + next.transition.seconds;
      }
    }
    const durationInFrames = Math.max(1, Math.ceil(stop * fps - EPS) - from);
    if (transitionFrames >= durationInFrames) add("error", `Scene "${scene.id}" (${r2(durationInFrames / fps)} s) is not longer than its transition (${r2(transitionFrames / fps)} s).`);
    end = from + durationInFrames;
    scenes.push({ id: scene.id, index, from, durationInFrames, transitionFrames, lines });
  });

  const lines = scenes.flatMap((s) => s.lines);
  lines.forEach((l, i) => {
    const next = lines[i + 1];
    if (next && next.start < l.end - EPS) add("error", `Lines "${l.id}" and "${next.id}" overlap by ${r2(l.end - next.start)} s. Lengthen the pause or shorten the transition.`);
  });
  const used = new Set(lines.map((l) => l.id));
  for (const l of script.lines) if (!used.has(l.id)) add("error", `Script line "${l.id}" is not in any scene.`);

  const estimated = lines.filter((l) => l.estimated).length;
  const kind = !lines.length ? "none" : estimated === lines.length ? "estimated" : estimated ? "mixed" : "measured";
  const total = end / fps;
  const off = Math.abs(total - project.durationSeconds);
  if (off > Math.max(DURATION_TOLERANCE.seconds, DURATION_TOLERANCE.ratio * project.durationSeconds)) {
    add(kind === "measured" || kind === "none" ? "error" : "warning", `The storyboard runs ${r2(total)} s; the target is ${project.durationSeconds} s${estimated ? " (narration is estimated)" : ""}.`);
  }
  return { fps, durationInFrames: end, scenes, lines, narration: kind, issues };
}

/** The narration with every line at its place in the video, for core/audio. Lines not recorded yet are silent. */
export function placedNarration(timeline: Pick<ProjectTimeline, "lines">, narration: Narration): PlacedNarration {
  const recorded = new Map(narration.lines.map((l) => [l.id, l]));
  return {
    ...narration,
    lines: timeline.lines.map((l) => ({
      ...(recorded.get(l.id) ?? { id: l.id, trim: 0, duration: l.end - l.start, timing: "estimated" as const }),
      start: l.start,
      words: l.words.map((w) => ({ ...w, start: w.start - l.start, end: w.end - l.start })),
    })),
  };
}

export const projectSafeArea = (p: Pick<VideoProject, "width" | "height" | "safeArea">): SafeArea => p.safeArea ?? marginSafeArea(p.width, p.height, 0.1);

/** Subtitle cues for the whole video. A cue never spans two lines, so it never crosses a scene change. */
export function timelineCues(timeline: Pick<ProjectTimeline, "lines">, rules: SubtitleRules, keepTogether: readonly string[] = []): Cue[] {
  const cues = timeline.lines.flatMap((l) => buildCues(l.words, { ...rules, keepTogether }));
  // buildCues() holds each cue as if nothing followed its line: hold them again as one track.
  return holdCues(cues.map((c) => ({ ...c, end: c.words?.at(-1)?.end ?? c.end })), rules);
}

/** Longest silence around a line that counts as an ordinary pause. A longer one is declared in the storyboard. */
export const ORDINARY_PAUSE = 2;
/** Pauses before, between and after the lines, in seconds. From the last word on, as it may fade out early. */
function pauses({ lines, durationInFrames, fps }: ProjectTimeline): [number, number][] {
  const total = durationInFrames / fps;
  return [undefined, ...lines].flatMap((line, i): [number, number][] => {
    const next = lines[i];
    if ((next?.start ?? total) - (line?.end ?? 0) > ORDINARY_PAUSE) return [];
    return [[line ? (line.words.at(-1)?.start ?? line.end) : 0, next ? (next.words[0]?.end ?? next.start) : total]];
  });
}

export interface TimelineQaOptions {
  scale?: number;
  /** The sound track: its loudness, and whether it is only a voice, so that pauses are silent. Absent: no sound. */
  sound?: { lufs: number; voiceOnly: boolean };
}

/** What technical QA should expect of a render of this timeline, and what is intentional in it. */
export function timelineQaContext(project: VideoProject, storyboard: Storyboard, timeline: ProjectTimeline, options: TimelineQaOptions = {}): QaContextInput {
  const { sound } = options;
  const { fps, scenes, durationInFrames } = timeline;
  const scale = options.scale ?? 1;
  const last = durationInFrames - 1;
  type Kind = keyof StoryboardScene["intentional"];
  const ranges = (kind: Kind, unit: "frames" | "seconds"): [number, number][] =>
    storyboard.scenes.flatMap((s, i) => {
      const intent = s.intentional[kind];
      if (!intent) return [];
      const { from, durationInFrames: n } = scenes[i]!;
      const list: [number, number][] = intent === true ? [[0, n / fps]] : intent;
      return list.map(([a, b]): [number, number] =>
        unit === "seconds" ? [from / fps + a, from / fps + b] : [Math.min(last, from + Math.round(a * fps)), Math.min(last, from + Math.max(Math.round(a * fps), Math.round(b * fps) - 1))],
      );
    });
  return {
    label: project.title ?? project.projectId,
    expected: { width: project.width * scale, height: project.height * scale, fps, frames: durationInFrames, requireAudio: sound !== undefined, lufs: sound?.lufs },
    intentional: {
      static: ranges("static", "frames"),
      black: ranges("black", "frames"),
      flicker: ranges("flicker", "frames"),
      silence: [...ranges("silence", "seconds"), ...(sound?.voiceOnly ? pauses(timeline) : [])],
      cuts: scenes.filter((s) => s.index > 0 && s.transitionFrames === 0).map((s) => s.from),
    },
    thresholds: project.qa.thresholds,
  };
}

const bare = (word: string) => word.normalize("NFC").toLowerCase().replace(/^[\p{P}\p{S}]+|[\p{P}\p{S}]+$/gu, "");
/** Time in the video, in seconds, when a phrase of a line begins to be spoken. Ignores case and punctuation. */
export function phraseStart(line: TimelineLine, phrase: string): number {
  const wanted = phrase.trim().split(/\s+/).map(bare);
  const words = line.words.map((w) => bare(w.text));
  const at = words.findIndex((_, i) => wanted.every((w, k) => words[i + k] === w));
  if (at < 0) throw new Error(`Line "${line.id}" does not contain "${phrase}".`);
  return line.words[at]!.start;
}
