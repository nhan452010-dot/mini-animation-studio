import { z } from "zod";
import { NarrationLineSchema } from "../../core/audio/schema";
import { buildCues, SUBTITLE_RULES, type Cue } from "../../core/typography";
import type { TimelineLine } from "../../core/workflow";
import film from "../../blender/tia-lua-1200-nam/film.json";
import script from "./script.json";

export const keepTogether = [
  ...script.keepTogether, "lưu huỳnh", "mật ong", "lâu đài", "hòa bình", "kim loại", "bất tử",
  "con người", "nhà giả kim", "lao thẳng xuống", "gầm ghế", "gần như",
];
const recording = z.object({ lines: z.array(NarrationLineSchema).min(1) });

// Recording words are relative to the line. Moving a line must never move a cut.
export function subtitles(planned: TimelineLine[], timing?: unknown): Cue[] {
  const lines = timing === undefined ? [] : recording.parse(timing).lines;
  const words = new Map(planned.map((line) => [line.id, line.words]));
  const seen = new Set<string>();
  for (const line of lines) {
    const plan = planned.find((l) => l.id === line.id);
    if (!plan || seen.has(line.id)) throw new Error(`Unknown or repeated line in timing.json: ${line.id}`);
    seen.add(line.id);
    if (!line.words.length) {
      if (line.timing === "estimated") continue;
      throw new Error(`Missing word times for ${line.id}`);
    }
    const start = line.start ?? plan.start;
    words.set(line.id, line.words.map((w) => ({ text: w.text, start: start + w.start, end: start + w.end })));
  }
  // Prefer one readable cue across a short hesitation, without extending the last syllable.
  const rules = { ...SUBTITLE_RULES.vertical, maxCharsPerLine: 25, minDuration: 1.6, minGap: 0, keepTogether };
  const cues = Array.from(words.values()).flatMap((group) => buildCues(group, rules));
  // The library normally holds short cues into pauses. Here even a short silence is deliberate.
  return cues.map((cue) => {
    const end = cue.words!.at(-1)!.end;
    if (end > film.seconds) throw new Error(`Speech ends outside the film: ${cue.text}`);
    return { ...cue, end };
  });
}
