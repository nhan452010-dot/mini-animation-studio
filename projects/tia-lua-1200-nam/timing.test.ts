import { describe, expect, it } from "vitest";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { NarrationSchema } from "../../core/audio/schema";
import { buildTimeline, ScriptSchema, StoryboardSchema } from "../../core/workflow";
import narration from "./narration.json";
import project from "./project.json";
import script from "./script.json";
import storyboard from "./storyboard.json";

const timeline = buildTimeline({
  project, script: ScriptSchema.parse(script), storyboard: StoryboardSchema.parse(storyboard),
  narration: NarrationSchema.parse(narration).lines,
});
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
  });

  it("repeats the captions of the film, each at its time", () => {
    expect(timeline.lines.map(({ start, end }) => [start, end])).toEqual(film.captions.map(({ t0, t1 }) => [t0, expect.closeTo(t1)]));
    const words = (rows: { text: string; count?: unknown }[]) => rows.filter(({ count }) => !count).map(({ text }) => text);
    script.lines.forEach(({ text }, i) => {
      for (const row of words(film.captions[i].rows)) expect(text).toContain(row);
    });
  });
});
