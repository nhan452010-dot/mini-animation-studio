import React from "react";
import { AbsoluteFill } from "remotion";
import { QaLayoutProbe } from "../../../core/qa/components/QaLayoutProbe";
import { FontGate, type Cue } from "../../../core/typography";
import { Footage } from "../src/Footage";
import { realisticFonts } from "../src/fonts";
import { FilmSubtitles, FilmTitle } from "../src/text";

export interface LakesideProps extends Record<string, unknown> {
  /** File inside public/ made with `render.py scenes/lakeside.py`, or null while it has not been rendered. */
  footage: string | null;
}

const cues: Cue[] = [
  { start: 2.7, end: 4.85, text: "Lửa vẫn cháy bên hồ,\nchờ người trở về." },
];

/** Sample of the style: Blender footage with title, subtitle and (from blender/scenes/lakeside.audio.json) sound. */
export const Lakeside: React.FC<LakesideProps> = ({ footage }) => (
  <AbsoluteFill>
    <FontGate fonts={realisticFonts}>
      <Footage src={footage} zoom={[1, 1.05]} focus={[0.5, 0.62]} />
      <FilmTitle title="Bên bờ hồ" caption="Một buổi tối yên bình" from={6} frames={70} />
      <FilmSubtitles cues={cues} />
      <QaLayoutProbe />
    </FontGate>
  </AbsoluteFill>
);
