import React from "react";
import { AbsoluteFill } from "remotion";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { QaLayoutProbe } from "../../core/qa/components/QaLayoutProbe";
import { FontGate, NEUTRAL_FAMILY, TextBlock, type TextStyle } from "../../core/typography";
import { Footage } from "../../styles/realistic/src/Footage";
import { realisticFonts } from "../../styles/realistic/src/fonts";
import type { Inputs } from "./Assembly";
import project from "./project.json";

const bloom = film.shots.find(({ id }) => id === "S17")!;
const at = bloom.t1 - film.grid;

const { width, height } = project;
const box = { x: width * 0.1, width: width * 0.8 };
const shadow = "0 2px 6px #0e0804, 0 1px 16px #0b0604";
const gold = "#f9ce91";
const face = (fontSize: number, letterSpacing: number, fontWeight: number, fontFamily = NEUTRAL_FAMILY): TextStyle =>
  ({ fontFamily, fontSize, letterSpacing, fontWeight, lineHeight: 1.36 });
const [name, age] = film.title.split(/ (?=\d)/);

const Title: React.FC = () => {
  const size = 154;
  const sub = 88;
  const rule = (to: string) => <span style={{ width: size * 0.76, height: 2, background: `linear-gradient(${to}, transparent, ${gold})` }} />;
  return (
    <>
      <TextBlock {...box} y={height * 0.61} align="center" maxLines={1} text={name}
        style={face(size, 0.045, 600, "Lora")} color="#fff3dc" shadow={shadow} qaId="title" />
      <div style={{ position: "absolute", top: height * 0.61 + 200, left: 0, right: 0, display: "flex", alignItems: "center", justifyContent: "center", gap: 24 }}>
        {rule("90deg")}
        <TextBlock width={sub * 7} text={age} style={face(sub, 0.13, 500)} color={gold} shadow={shadow} align="center" maxLines={1} qaId="title-years" />
        {rule("270deg")}
      </div>
    </>
  );
};

const Cover: React.FC<Inputs> = ({ film: source, clips }) => {
  const clip = clips && `${clips.replace(/\/$/, "")}/${bloom.id.toLowerCase()}.mp4`;
  const src = source || clip;
  return (
    <AbsoluteFill style={{ background: "#110f0d" }}>
      <FontGate fonts={realisticFonts}>
        {src && <Footage src={src} from={source ? at : at - bloom.t0} />}
        <AbsoluteFill style={{ background: "linear-gradient(transparent 52%, rgba(7,6,13,.70) 72%, rgba(7,6,13,.58) 100%)" }} />
        <Title />
        <QaLayoutProbe />
      </FontGate>
    </AbsoluteFill>
  );
};

export const cover = {
  component: Cover, id: `Project-${project.projectId}-Cover`, durationInFrames: 1,
  width: project.width, height: project.height, fps: project.fps,
};
