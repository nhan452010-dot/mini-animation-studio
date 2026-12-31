import React, { createContext, useContext } from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { useScene } from "../../core/workflow";
import { Footage } from "../../styles/realistic/src/Footage";
import { Labels } from "./Labels";
import { Subtitles } from "./Subtitles";
import type { Tracks } from "./Sound";

export type Inputs = {
  film?: string;
  clips?: string;
  timing?: string;
  audio?: Tracks;
};

const Sources = createContext<Inputs>({});

// The workflow creates both the full video and scene excerpts. Give both the same private inputs.
export function withInputs(Video: React.ComponentType) {
  return function Edit(props: Inputs) {
    if (props.film && props.clips) throw new Error("Choose either film or clips.");
    return <Sources.Provider value={props}><Video /></Sources.Provider>;
  };
}

const Placeholder: React.FC<{ id: string; start: number }> = ({ id, start }) => {
  const seconds = start + useCurrentFrame() / film.fps;
  return (
    <AbsoluteFill style={{ background: "#110f0d", color: "#c3b5a7", alignItems: "center", justifyContent: "center", font: "42px monospace" }}>
      {id} · {seconds.toFixed(2)} s
    </AbsoluteFill>
  );
};

export const ShotScene: React.FC = () => {
  const sources = useContext(Sources);
  const { scene, timing } = useScene();
  if (sources.film) return null;
  return scene.id.split("-").map((id) => {
    const shot = film.shots.find((s) => s.id.toLowerCase() === id)!;
    const start = Math.round(shot.t0 * film.fps);
    return (
      <Sequence key={id} name={shot.name} from={start - timing.from} durationInFrames={Math.round(shot.t1 * film.fps) - start}>
        {sources.clips
          ? <Footage src={`${sources.clips.replace(/\/$/, "")}/${id}.mp4`} />
          : <Placeholder id={shot.id} start={shot.t0} />}
      </Sequence>
    );
  });
};

// A continuous film has one decoder and one clock across all cuts.
export const Assembly: React.FC = () => {
  const sources = useContext(Sources);
  return (
    <>
      {sources.film && <Footage src={sources.film} />}
      <Labels />
      <Subtitles key={sources.timing} timing={sources.timing} audio={sources.audio} />
    </>
  );
};
