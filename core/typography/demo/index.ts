import type { CompositionDef } from "../../render/compositions";
import { FORMATS } from "../../render/formats";
import { GlyphsDemo, LayoutDemo, MotionDemo, NARRATION_WORDS, ScienceDemo, SubtitlesDemo } from "./TypographyDemos";

const vertical = FORMATS["vertical-9x16"];
const horizontal = FORMATS["horizontal-16x9"];
const def = (id: string, component: CompositionDef["component"], durationInFrames: number, format = vertical as typeof vertical | typeof horizontal, defaultProps = {}): CompositionDef => ({
  id: `Core-Typography-${id}`,
  component,
  durationInFrames,
  fps: format.fps,
  width: format.width,
  height: format.height,
  defaultProps,
});
const subtitleFrames = Math.ceil((NARRATION_WORDS[NARRATION_WORDS.length - 1].end + 0.8) * vertical.fps);

/** Neutral technical previews and the fixtures of `npm run typography:verify`. */
export const compositions: CompositionDef[] = [
  def("Glyphs", GlyphsDemo, 1),
  def("Layout", LayoutDemo, 1),
  def("Science", ScienceDemo, 1),
  def("Motion", MotionDemo, 120),
  def("Subtitles", SubtitlesDemo, subtitleFrames, vertical, { look: "words" }),
  def("Subtitles-Wide", SubtitlesDemo, subtitleFrames, horizontal, { look: "plate" }),
];
