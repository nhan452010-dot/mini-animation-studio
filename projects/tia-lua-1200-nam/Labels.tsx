import React from "react";
import { useCurrentFrame } from "remotion";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { AnimatedNumber, NEUTRAL_FAMILY, TextBlock, type TextStyle } from "../../core/typography";
import project from "./project.json";

const { width, height } = project;
const left = width * 0.06;
const top = height * 0.08;
const box = { x: width * 0.1, width: width * 0.8 };
const shadow = "0 2px 6px #0e0804, 0 1px 16px #0b0604";
const gold = "#f9ce91";
const ivory = "#fff3dc";
const face = (fontSize: number, letterSpacing: number, fontWeight = 600, fontFamily = NEUTRAL_FAMILY): TextStyle =>
  ({ fontFamily, fontSize, letterSpacing, fontWeight, lineHeight: 1.36 });

type Label = typeof film.labels[number];
const title = film.labels.find((label) => label.style === "title")!.text;
const [name, age] = title.split(/ (?=\d)/);

export const Title: React.FC<{ cover?: boolean }> = ({ cover }) => {
  if (!cover) {
    return (
      <div data-qa-id="title" style={{ position: "absolute", top: height * 0.06, width, textAlign: "center",
        fontFamily: "Lora", fontWeight: 600, fontSize: 92, letterSpacing: "0.045em", color: ivory, textShadow: shadow }}>
        {name} <span style={{ fontFamily: NEUTRAL_FAMILY, fontWeight: 500, fontSize: 64, letterSpacing: "0.09em", color: gold }}>{age}</span>
      </div>
    );
  }
  const y = height * 0.61;
  const size = 154;
  const line = 200;
  const sub = 88;
  return (
    <>
      <TextBlock {...box} y={y} align="center" maxLines={1} text={name}
        style={face(size, 0.045, 600, "Lora")} color={ivory} shadow={shadow} qaId="title" />
      <div style={{ position: "absolute", top: y + line, left, right: left, display: "flex", alignItems: "center", justifyContent: "center", gap: 24 }}>
        <span style={{ width: size * 0.76, height: 2, background: `linear-gradient(90deg, transparent, ${gold})` }} />
        <TextBlock width={sub * 7} text={age} style={face(sub, 0.13, 500)} color={gold} shadow={shadow} align="center" maxLines={1} qaId="title-years" />
        <span style={{ width: size * 0.76, height: 2, background: `linear-gradient(90deg, ${gold}, transparent)` }} />
      </div>
    </>
  );
};

const looks = {
  place: { ...face(39, 0.08), lineHeight: 1.6 },
  note: face(31, 0.005, 500),
  word: face(48, 0.09, 600, "Lora"),
};

const LabelText: React.FC<{ label: Label; second: boolean }> = ({ label, second }) => {
  const { style, text, t0, t1 } = label;
  if (style === "title") return <Title />;
  if (style === "counter") {
    const [from, to] = text.split("→").map(Number);
    return (
      <div style={{ position: "absolute", top, left, textShadow: shadow }}>
        <AnimatedNumber from={from} to={to} start={Math.round(t0 * film.fps)} duration={Math.round((t1 - t0 - film.grid) * film.fps)}
          easing={(t) => t} format={{ grouping: false }} style={face(55, 0.06)} color={gold} qaId="counter" />
      </div>
    );
  }
  if (style === "metal") {
    const [symbol, name] = text.split(" · ");
    return (
      <div style={{ position: "absolute", top, left }}>
        <div data-qa-id="metal" style={{ color: ivory, fontFamily: NEUTRAL_FAMILY, fontWeight: 600, fontSize: 42, letterSpacing: "0.07em", textShadow: shadow }}>
          <span style={{ color: gold, fontFamily: "Lora", fontSize: 60 }}>{symbol}</span>
          <span style={{ color: gold, verticalAlign: "3px" }}> · </span>{name}
        </div>
      </div>
    );
  }
  // Centre the ink in the ruled column immediately right of the characters.
  if (style === "word") {
    return <TextBlock x={width * 0.585} width={width * 0.2} y={height * 0.43 - 40} height={80}
      valign="middle" align="center" style={looks.word} text={text} maxLines={1} qaId={style} color="#3c2214" />;
  }
  const font = style === "note" ? looks.note : looks.place;
  return (
    <TextBlock x={left} width={width * (style === "note" ? 0.34 : 0.4)} y={top + (second ? 63 : 0)} align="left"
      style={font} text={text} maxLines={2} qaId={style}
      color={style === "note" ? ivory : gold}
      outline={{ color: "#180f0a", width: 0.04 }}
      shadow={style === "note" ? `0 0 5px #090813, ${shadow}` : shadow} />
  );
};

export const Labels: React.FC = () => {
  const time = useCurrentFrame() / film.fps;
  const visible = film.labels.filter(({ t0, t1 }) => time >= t0 && time < t1);
  return visible.map((label, index) => <LabelText key={label.t0} label={label} second={index > 0} />);
};
