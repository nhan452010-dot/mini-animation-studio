/** Times are in seconds, so a cue list is independent of the frame rate. */
export interface TimedWord {
  /** One token of the script; a whole \ce{…} or \m{…} is one word. */
  text: string;
  start: number;
  end: number;
}

export interface Cue {
  start: number;
  end: number;
  /** Text with optional markup. "\n" forces a line break. */
  text: string;
  /** Word timings for highlighting; one entry per token of `text`. */
  words?: TimedWord[];
}

export interface SubtitleRules {
  maxLines: number;
  /** Used to group words into cues; the rendered line still wraps by measured width. */
  maxCharsPerLine: number;
  /** Reading speed limit, characters per second. */
  maxCharsPerSecond: number;
  /** Seconds. */
  minDuration: number;
  maxDuration: number;
  /** Seconds between consecutive cues. */
  minGap: number;
}

/**
 * Line length and reading speed for "horizontal" follow the Netflix Vietnamese Timed Text Style
 * Guide (42 characters, 2 lines, 17 cps for adults; it asks 13 cps for children). "vertical" is a
 * studio default for large type on a 9:16 canvas. Durations and gap are studio defaults.
 */
export const SUBTITLE_RULES = {
  horizontal: { maxLines: 2, maxCharsPerLine: 42, maxCharsPerSecond: 17, minDuration: 0.9, maxDuration: 7, minGap: 0.067 },
  vertical: { maxLines: 2, maxCharsPerLine: 26, maxCharsPerSecond: 17, minDuration: 0.9, maxDuration: 5, minGap: 0.067 },
} as const satisfies Record<string, SubtitleRules>;
