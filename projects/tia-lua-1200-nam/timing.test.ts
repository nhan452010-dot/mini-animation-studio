import { describe, expect, it } from "vitest";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { NarrationSchema } from "../../core/audio/schema";
import { cueAtFrame, SUBTITLE_RULES, checkCues } from "../../core/typography";
import { buildTimeline, ScriptSchema, StoryboardSchema } from "../../core/workflow";
import narration from "./narration.json";
import project from "./project.json";
import script from "./script.json";
import storyboard from "./storyboard.json";
import { subtitles } from "./timing";

const timeline = buildTimeline({
  project, script: ScriptSchema.parse(script), storyboard: StoryboardSchema.parse(storyboard),
  narration: NarrationSchema.parse(narration).lines,
});
const cues = subtitles(timeline.lines);
const frame = (t: number) => Math.round(t * film.fps);

describe("fireworks edit", () => {
  it("keeps every shot inside its scene and stops on the last source frame", () => {
    expect(timeline.scenes.flatMap((s) => s.id.split("-"))).toEqual(film.shots.map((s) => s.id.toLowerCase()));
    for (const scene of timeline.scenes) {
      const ids = scene.id.split("-");
      const shots = film.shots.filter((s) => ids.includes(s.id.toLowerCase()));
      expect(scene.from).toBe(frame(shots[0].t0));
      expect(scene.from + scene.durationInFrames).toBe(frame(shots.at(-1)!.t1));
    }
    expect(timeline.durationInFrames).toBe(frame(film.seconds));
    expect(timeline.fps).toBe(film.fps);
    expect([project.width, project.height]).toEqual(film.size);
    for (const f of [0, timeline.durationInFrames - 1]) expect(cueAtFrame(cues, f, film.fps)).toBeNull();
  });

  it("shows all words, crosses cuts and leaves the written silences empty", () => {
    expect(cues.map((c) => c.text).join(" ")).toBe(film.lines.map((l) => l.text).join(" "));
    expect(checkCues(cues, SUBTITLE_RULES.vertical).filter((c) => c.severity === "error")).toEqual([]);
    for (const { t0, t1 } of film.lines) {
      const active = cues.filter((cue) => cue.start >= t0 && cue.start < t1);
      expect(active[0].start).toBeCloseTo(t0);
      expect(active.at(-1)!.end).toBeCloseTo(t1);
      for (const cut of film.cuts.filter((c) => t0 < c.t && c.t < t1)) {
        expect(cueAtFrame(cues, frame(cut.t), film.fps)).not.toBeNull();
      }
    }
  });

  it("uses recording-relative words and preserves the other lines and cuts", () => {
    const plan = timeline.lines.find(({ words }) => words.length === 1)!;
    const start = plan.start + 0.02;
    const line = {
      id: plan.id, start, duration: 0.45, timing: "recognition",
      words: [{ text: plan.words[0].text, start: 0.1, end: 0.37 }],
    };
    const measured = subtitles(timeline.lines, { lines: [line] });
    const at = (f: number) => cueAtFrame(measured, f, film.fps)?.cue.text;
    expect(at(frame(start + 0.1) - 1)).toBeUndefined();
    expect(at(frame(start + 0.1))).toBe(line.words[0].text);
    expect(at(frame(start + 0.37))).toBeUndefined();
    expect(measured[0]).toEqual(cues[0]);
    expect(() => subtitles(timeline.lines, { lines: [line, line] })).toThrow(/repeated/);
    expect(() => subtitles(timeline.lines, { lines: [{ ...line, id: "unknown" }] })).toThrow(/Unknown/);
  });
});
