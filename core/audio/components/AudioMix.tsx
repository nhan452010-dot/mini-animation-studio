import React, { useMemo } from "react";
import { Html5Audio, Sequence, useVideoConfig } from "remotion";
import { planAudio, type PlacedNarration } from "../plan";
import type { AudioMixConfig, SoundIdentity } from "../schema";

export interface AudioMixProps {
  mix: AudioMixConfig;
  narration?: PlacedNarration;
  identity?: SoundIdentity;
  /** Turns a path of the configuration into a URL, e.g. (p) => staticFile(`projects/demo/${p}`). */
  resolveUrl: (file: string) => string;
  /** Length of the whole mix, when the composition shows only a part of the video. Default: the composition's length. */
  durationInFrames?: number;
}

/**
 * Plays narration, music, ambience and effects while you work in the Studio. Mount it once, at
 * composition level: its times are video times. A configuration error stops the render.
 *
 * Deliver with the mixdown (core/audio/node/mixdown.ts, `audio.file` of a render job), not with this:
 * Remotion renders volume curves in steps of 1/97 of full scale, held for a whole frame, and mixes in
 * 16 bit, which is audible on quiet, ducked music.
 */
export const AudioMix: React.FC<AudioMixProps> = ({ mix, narration, identity, resolveUrl, ...props }) => {
  const video = useVideoConfig();
  const { fps } = video;
  const durationInFrames = props.durationInFrames ?? video.durationInFrames;
  const plan = useMemo(() => planAudio(mix, narration, { fps, durationInFrames, identity }), [mix, narration, fps, durationInFrames, identity]);
  const errors = plan.issues.filter((i) => i.severity === "error");
  if (errors.length) throw new Error(`Audio mix: ${errors.map((e) => `${e.id}: ${e.message}`).join(" ")}`);
  return (
    <>
      {plan.clips.map((c) => (
        <Sequence key={c.id} name={`${c.kind}: ${c.id}`} from={c.from} durationInFrames={c.frames} layout="none">
          <Html5Audio src={resolveUrl(c.file)} trimBefore={c.trim * fps} volume={(frame) => c.gainAt(frame / fps)} />
        </Sequence>
      ))}
    </>
  );
};
