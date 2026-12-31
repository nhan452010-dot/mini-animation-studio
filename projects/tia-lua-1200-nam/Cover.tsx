import React from "react";
import { AbsoluteFill } from "remotion";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { QaLayoutProbe } from "../../core/qa/components/QaLayoutProbe";
import { FontGate } from "../../core/typography";
import { Footage } from "../../styles/realistic/src/Footage";
import { realisticFonts } from "../../styles/realistic/src/fonts";
import type { Inputs } from "./Assembly";
import { Title } from "./Labels";
import project from "./project.json";

const bloom = film.shots.find(({ id }) => id === "S17")!;
const at = bloom.t1 - film.grid;

const Cover: React.FC<Inputs> = ({ film: source, clips }) => {
  const clip = clips && `${clips.replace(/\/$/, "")}/${bloom.id.toLowerCase()}.mp4`;
  return (
    <AbsoluteFill style={{ background: "#110f0d" }}>
      <FontGate fonts={realisticFonts}>
        {source || clip ? <Footage src={source || clip!} from={source ? at : at - bloom.t0} /> : null}
        <AbsoluteFill style={{ background: "linear-gradient(transparent 47%, rgba(7,6,13,.8) 65%, rgba(7,6,13,.18) 87%)" }} />
        <Title cover />
        <QaLayoutProbe />
      </FontGate>
    </AbsoluteFill>
  );
};

export const cover = {
  component: Cover, id: `Project-${project.projectId}-Cover`, durationInFrames: 1,
  width: project.width, height: project.height, fps: project.fps,
};
