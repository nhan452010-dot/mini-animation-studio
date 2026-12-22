/** Neutral technical demos: they show what is heard, and carry no style. */
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { QaLayoutProbe } from "../../qa/components/QaLayoutProbe";
import { marginSafeArea } from "../../render/formats";
import { SubtitleTrack } from "../../typography/components/SubtitleTrack";
import { TextBlock } from "../../typography/components/TextBlock";
import { FontGate } from "../../typography/font-loading";
import { neutralFonts } from "../../typography/fonts/neutral";
import { NEUTRAL_PRESETS, resolvePreset } from "../../typography/presets";
import { buildCues } from "../../typography/subtitles/build";
import { SUBTITLE_RULES } from "../../typography/subtitles/types";
import { AudioMix } from "../components/AudioMix";
import { gainToDb } from "../gain";
import { narrationWords, planAudio } from "../plan";
import { beatAt, beatPulse, beatsInVideo, bandLevel } from "../sync";
import { demoMix, demoMusic, demoNarration, syncMix } from "./config";
import absorb from "./fixtures/absorb.mp3";
import grow from "./fixtures/grow.mp3";
import musicUrl from "./fixtures/music.mp3";
import react from "./fixtures/react.mp3";
import tick from "./fixtures/tick.wav";

const URLS: Record<string, string> = { "absorb.mp3": absorb, "react.mp3": react, "grow.mp3": grow, "music.mp3": musicUrl, "tick.wav": tick };
const resolveUrl = (file: string) => URLS[file]!;
const C = { bg: "#16191d", panel: "#1e2228", text: "#e8ebef", dim: "#8a939f", music: "#7fb2ff", voice: "#ffb27a", grid: "#343b45" };
const FONTS = [neutralFonts];
const KEEP = ["ánh sáng", "không khí", "hấp thụ", "quang hợp", "phản ứng", "thức ăn", "cây xanh", "lớn lên", "Lá cây"];
const X = 144;
const W = 1440 - 2 * X;

/** Voice, music gain and beats on one time axis, with subtitles from the real recording. */
export const MixDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const end = durationInFrames / fps;
  const x = (s: number) => (s / end) * W;
  const plan = useMemo(() => planAudio(demoMix, demoNarration, { fps, durationInFrames }), [fps, durationInFrames]);
  const words = useMemo(() => narrationWords(demoNarration), []);
  const cues = useMemo(() => buildCues(words, { ...SUBTITLE_RULES.vertical, keepTogether: KEEP }), [words]);
  const track = demoMix.tracks[0]!;
  const beats = useMemo(() => beatsInVideo(track, demoMusic, end), [track, end]);
  const music = plan.clips.filter((c) => c.kind === "music");
  const musicDb = (s: number) => {
    const clip = music.find((c) => s >= c.start && s < c.start + c.duration);
    return clip ? gainToDb(clip.gainAt(s - clip.start)) : -Infinity;
  };
  const top = Math.max(...Array.from({ length: 200 }, (_, i) => musicDb((i / 200) * end)));
  const LANE = 260;
  const y = (db: number) => Math.min(LANE, ((top - db) / 24) * LANE);
  const curve = Array.from({ length: W / 4 + 1 }, (_, i) => `${i ? "L" : "M"}${i * 4} ${y(musicDb(((i * 4) / W) * end)).toFixed(1)}`).join("");
  const preset = (k: keyof typeof NEUTRAL_PRESETS) => resolvePreset(NEUTRAL_PRESETS[k], { width, height });
  const label = preset("label").style;
  const bar = beatAt(beats, t);
  const inFile = (t - track.start) % demoMusic.duration;
  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <FontGate fonts={FONTS}>
        <TextBlock qaId="title" text="Giọng đọc, nhạc và nhịp" style={preset("heading").style} color={C.text} x={X} y={260} width={W} />

        <TextBlock text="nhịp" style={label} color={C.dim} x={X} y={440} width={W} />
        {[0, 1, 2, 3].map((k) => {
          const on = bar.index >= 0 && bar.index % 4 === k ? beatPulse(beats, t, { halfLife: 0.14 }) : 0;
          const size = 150 + 50 * on;
          return <div key={k} style={{ position: "absolute", left: X + 144 + k * 288 - size / 2, top: 620 - size / 2, width: size, height: size, borderRadius: size, background: C.music, opacity: 0.25 + 0.75 * on }} />;
        })}

        <TextBlock text="thấp, trung, cao" style={label} color={C.dim} x={X} y={770} width={W} />
        {(["low", "mid", "high"] as const).map((band, k) => (
          <div key={band} style={{ position: "absolute", left: X, top: 840 + k * 60, width: W, height: 36, background: C.panel }}>
            <div style={{ height: 36, width: `${bandLevel(demoMusic, band, inFile) * 100}%`, background: C.music, opacity: 1 - k * 0.25 }} />
          </div>
        ))}

        <TextBlock text="giọng đọc: từng từ" style={label} color={C.dim} x={X} y={1080} width={W} />
        <TextBlock text="âm lượng nhạc: hạ xuống khi có giọng" style={label} color={C.dim} x={X} y={1310} width={W} />
        <svg width={W} height={900} style={{ position: "absolute", left: X, top: 1150, overflow: "visible" }}>
          {words.map((w, i) => {
            const active = t >= w.start && t < w.end;
            return <rect key={i} x={x(w.start) + 1} y={0} width={Math.max(2, x(w.end - w.start) - 2)} height={90} fill={C.voice} opacity={active ? 1 : 0.4} />;
          })}
          <g transform="translate(0 230)">
            {beats.map((b) => <line key={b} x1={x(b)} x2={x(b)} y1={0} y2={LANE} stroke={C.grid} strokeWidth={2} />)}
            <path d={`${curve}L${W} ${LANE}L0 ${LANE}Z`} fill={C.music} opacity={0.25} />
            <path d={curve} fill="none" stroke={C.music} strokeWidth={5} />
          </g>
          <path d={`M${x(t)} -10V100M${x(t)} 220V${240 + LANE}`} stroke={C.text} strokeWidth={4} />
        </svg>
        <SubtitleTrack cues={cues} preset={preset("subtitle")} safeArea={marginSafeArea(width, height, 0.1)} offset={{ y: -120 }} color={C.text}
          keepTogether={KEEP} wordColors={{ past: C.text, active: "#ffd23f", future: C.dim }} />
        <QaLayoutProbe />
      </FontGate>
      <AudioMix mix={demoMix} narration={demoNarration} resolveUrl={resolveUrl} />
    </AbsoluteFill>
  );
};

/** White on the frame of each tick. */
export const SyncDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const flash = syncMix.tracks.some((t) => Math.round(t.start * fps) === frame);
  return (
    <AbsoluteFill style={{ backgroundColor: flash ? "#fff" : "#000" }}>
      <AudioMix mix={syncMix} resolveUrl={resolveUrl} />
    </AbsoluteFill>
  );
};
