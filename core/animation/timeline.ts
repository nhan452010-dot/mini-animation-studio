/**
 * Declarative timelines for sequencing and synchronizing animations.
 * A timeline is built once (pure data), then queried per frame.
 */
import { type EasingFn, linear } from './easing';
import { progress } from './time';

export interface Segment {
  readonly name: string;
  readonly start: number;
  readonly duration: number;
  readonly end: number;
}

/**
 * Placement of a new segment:
 *  - number: absolute start frame
 *  - '+=N' / '-=N': relative to the end of the previous segment (gap / overlap)
 *  - '<' or '<+=N': relative to the start of the previous segment (run in parallel)
 *  - '@name' / '@name+=N' / '@name-=N': relative to the start of a named segment
 *  - '>name' / '>name+=N': relative to the end of a named segment
 */
export type Placement = number | string;

export interface Timeline {
  readonly segments: readonly Segment[];
  /** Frame at which the last segment ends. */
  readonly duration: number;
  get(name: string): Segment;
  /** Progress (0..1) of a segment at frame. */
  progress(name: string, frame: number, easing?: EasingFn): number;
  /** Frame relative to the segment start (can be negative / exceed duration). */
  localFrame(name: string, frame: number): number;
  /** Names of segments active at frame (start <= frame < end). */
  active(frame: number): string[];
  /** Markers (frame numbers) for every segment start, e.g. for audio sync. */
  markers(): Record<string, number>;
}

export interface TimelineBuilder {
  add(name: string, duration: number, at?: Placement): TimelineBuilder;
  build(): Timeline;
}

const parseOffset = (s: string): number => {
  const m = /^([+-])=(-?\d+(?:\.\d+)?)$/.exec(s);
  if (!m) throw new Error(`timeline: invalid offset "${s}"`);
  return (m[1] === '+' ? 1 : -1) * Number(m[2]);
};

export const createTimeline = (): TimelineBuilder => {
  const segments: Segment[] = [];
  const byName = new Map<string, Segment>();

  const resolveStart = (at: Placement | undefined): number => {
    const prev = segments[segments.length - 1];
    if (at === undefined) return prev ? prev.end : 0;
    if (typeof at === 'number') return at;
    if (at.startsWith('+=') || at.startsWith('-=')) return (prev ? prev.end : 0) + parseOffset(at);
    if (at.startsWith('<')) return (prev ? prev.start : 0) + (at.length > 1 ? parseOffset(at.slice(1)) : 0);
    const m = /^([@>])([^+\-=]+)((?:[+-]=-?\d+(?:\.\d+)?)?)$/.exec(at);
    if (!m) throw new Error(`timeline: invalid placement "${at}"`);
    const ref = byName.get(m[2]);
    if (!ref) throw new Error(`timeline: unknown segment "${m[2]}"`);
    return (m[1] === '@' ? ref.start : ref.end) + (m[3] ? parseOffset(m[3]) : 0);
  };

  const builder: TimelineBuilder = {
    add(name, duration, at) {
      if (byName.has(name)) throw new Error(`timeline: duplicate segment "${name}"`);
      if (duration < 0) throw new RangeError('timeline: duration must be >= 0');
      const start = resolveStart(at);
      const seg: Segment = { name, start, duration, end: start + duration };
      segments.push(seg);
      byName.set(name, seg);
      return builder;
    },
    build() {
      const frozen = segments.slice();
      const map = new Map(byName);
      const get = (name: string): Segment => {
        const s = map.get(name);
        if (!s) throw new Error(`timeline: unknown segment "${name}"`);
        return s;
      };
      return {
        segments: frozen,
        duration: frozen.reduce((m, s) => Math.max(m, s.end), 0),
        get,
        progress: (name, frame, easing = linear) => {
          const s = get(name);
          return progress(frame, s.start, s.duration, { easing });
        },
        localFrame: (name, frame) => frame - get(name).start,
        active: (frame) => frozen.filter((s) => frame >= s.start && frame < s.end).map((s) => s.name),
        markers: () => Object.fromEntries(frozen.map((s) => [s.name, s.start])),
      };
    },
  };
  return builder;
};

/** Back-to-back sequence of durations with an optional gap (negative gap = overlap). */
export const sequence = (durations: readonly number[], gap = 0, start = 0): Segment[] => {
  let t = start;
  return durations.map((duration, i) => {
    const seg = { name: String(i), start: t, duration, end: t + duration };
    t += duration + gap;
    return seg;
  });
};
