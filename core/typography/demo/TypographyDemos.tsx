/**
 * Neutral technical compositions for core/typography. They prove measuring, Vietnamese rendering,
 * formulas, subtitles and text motion; they are not artistic presets of any Style Pack.
 */
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Easing } from "../../animation/easing";
import { QaLayoutProbe } from "../../qa/components/QaLayoutProbe";
import { marginSafeArea } from "../../render/formats";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { SubtitleTrack, type SubtitleTrackProps } from "../components/SubtitleTrack";
import { TextBlock } from "../components/TextBlock";
import { TypographyProbe } from "../components/TypographyProbe";
import { FontGate } from "../font-loading";
import { neutralFonts } from "../fonts/neutral";
import { NEUTRAL_PRESETS, resolvePreset } from "../presets";
import { buildCues, estimateWordTimings } from "../subtitles/build";
import { SUBTITLE_RULES } from "../subtitles/types";
import { SCIENTIFIC_SYMBOLS } from "../symbols";
import { VIETNAMESE_LETTERS } from "../vietnamese";

const C = { bg: "#16191d", panel: "#1e2228", text: "#e8ebef", dim: "#8a939f", accent: "#7fb2ff", warm: "#ffb27a" };
const FONTS = [neutralFonts];

const usePresets = () => {
  const { width, height } = useVideoConfig();
  return useMemo(() => {
    const p = (k: keyof typeof NEUTRAL_PRESETS) => resolvePreset(NEUTRAL_PRESETS[k], { width, height });
    return { title: p("title"), heading: p("heading"), body: p("body"), label: p("label"), subtitle: p("subtitle"), number: p("number") };
  }, [width, height]);
};

const Stage: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <AbsoluteFill style={{ backgroundColor: C.bg }}>
    <FontGate fonts={FONTS}>
      {children}
      <TypographyProbe />
      <QaLayoutProbe />
    </FontGate>
  </AbsoluteFill>
);

const Panel: React.FC<{ x: number; y: number; width: number; height: number }> = (r) => (
  <div style={{ position: "absolute", left: r.x, top: r.y, width: r.width, height: r.height, background: C.panel, borderRadius: 16 }} />
);

const MARGIN = 100;
const INNER = 1440 - 2 * MARGIN;

/** Every Vietnamese letter and scientific symbol, plus stacked diacritics on consecutive lines. */
const Glyphs: React.FC = () => {
  const p = usePresets();
  const half = VIETNAMESE_LETTERS.length / 2;
  const grid = (chars: readonly string[], y: number, cols: number, weight: number, size: number) => {
    const cell = INNER / cols;
    return chars.map((ch, i) => (
      <TextBlock key={ch} text={ch} style={{ ...p.body.style, fontWeight: weight, fontSize: size }} color={C.text} align="center"
        x={MARGIN + (i % cols) * cell} y={y + Math.floor(i / cols) * size * 1.5} width={cell} />
    ));
  };
  return (
    <>
      <TextBlock qaId="title" text="Bảng chữ tiếng Việt" style={p.heading.style} color={C.text} x={MARGIN} y={130} width={INNER} />
      {grid(VIETNAMESE_LETTERS.slice(0, half), 260, 15, 400, 54)}
      {grid(VIETNAMESE_LETTERS.slice(half), 700, 15, 700, 54)}
      <TextBlock text="Dấu chồng ở dòng sát nhau" style={p.label.style} color={C.dim} x={MARGIN} y={1150} width={INNER} />
      <TextBlock qaId="stacked" text={"ẤẦẨẪ ẾỀỂỄ ỐỒỔỖ\nẬẶ Ệ Ộ Ợ Ự Ỵ gjpqy\nẮẰẲẴ ỚỜỞỠ ỨỪỬỮ"} style={{ ...p.title.style, fontSize: 104 }} color={C.text} x={MARGIN} y={1215} width={INNER} />
      <TextBlock text="Ký hiệu khoa học" style={p.label.style} color={C.dim} x={MARGIN} y={1690} width={INNER} />
      {grid(SCIENTIFIC_SYMBOLS, 1745, 16, 500, 54)}
      <TextBlock qaId="pangram" text="Do bạch kim rất quý nên sẽ dùng để lắp vô xương. Tâm tưởng tôi tỏ tình tới Tú từ tháng tư, thú thật, tôi thương Tâm thì tôi thì thầm thử Tâm thế thôi."
        style={p.body.style} color={C.text} x={MARGIN} y={2150} width={INNER} />
    </>
  );
};

const PARAGRAPH = "Ánh sáng mặt trời đi 150 triệu km trong khoảng 8 phút 20 giây trước khi chạm vào những chiếc lá đầu tiên của khu rừng";
const KEEP = ["ánh sáng", "mặt trời", "quang hợp", "năng lượng", "không khí", "Trái Đất", "bề mặt", "khu rừng", "nhà máy", "hoá học"];

/** Greedy vs balanced wrapping, alignment, and shrink-to-fit in three fixed boxes. */
const Layout: React.FC = () => {
  const p = usePresets();
  const style = { ...p.body.style, fontSize: 60, lineHeight: 1.4 };
  const row = (y: number, label: string, block: Partial<React.ComponentProps<typeof TextBlock>>) => (
    <>
      <TextBlock text={label} style={p.label.style} color={C.dim} x={MARGIN} y={y} width={INNER} />
      <Panel x={MARGIN} y={y + 65} width={INNER} height={400} />
      <TextBlock qaId={label} text={PARAGRAPH} style={style} color={C.text} x={MARGIN + 60} y={y + 85} width={INNER - 120} height={360} valign="middle" {...block} />
    </>
  );
  const fits = ["Quang hợp", "Quang hợp biến ánh sáng thành năng lượng", "Quang hợp biến ánh sáng thành năng lượng hoá học, nuôi sống gần như toàn bộ sinh vật trên bề mặt Trái Đất"];
  return (
    <>
      <TextBlock qaId="title" text="Xuống dòng và chống tràn" style={p.heading.style} color={C.text} x={MARGIN} y={130} width={INNER} />
      {row(260, "greedy, trái", { wrap: "greedy" })}
      {row(765, "balanced, giữa", { align: "center", keepTogether: KEEP })}
      {row(1270, "balanced, đáy rộng, phải", { align: "right", bottomHeavy: true, keepTogether: KEEP })}
      <TextBlock text="Tự co chữ trong khung cố định, không tách cụm từ" style={p.label.style} color={C.dim} x={MARGIN} y={1775} width={INNER} />
      {fits.map((t, i) => {
        const w = (INNER - 80) / 3;
        const x = MARGIN + i * (w + 40);
        return (
          <React.Fragment key={t}>
            <Panel x={x} y={1840} width={w} height={420} />
            <TextBlock qaId={`fit-${i}`} text={t} style={{ ...p.title.style, fontSize: 120 }} minFontSize={18} maxLines={i === 2 ? 8 : 4} color={C.accent} align="center" valign="middle"
              x={x + 24} y={1860} width={w - 48} height={380} keepTogether={KEEP} />
          </React.Fragment>
        );
      })}
    </>
  );
};

const FORMULAS: [string, string][] = [
  ["Quang hợp", "\\ce{6CO2 + 6H2O ->[ánh sáng][diệp lục] C6H12O6 + 6O2}"],
  ["Nhiệt phân, có điều kiện", "\\ce{2KClO3 ->[t°, MnO2] 2KCl + 3O2 ^}"],
  ["Cân bằng", "\\ce{N2 + 3H2 <=>[t°, p, xt] 2NH3}"],
  ["Ion và kết tủa", "\\ce{Ba^2+ + SO4^2- -> BaSO4 v}"],
  ["Phức chất, ngậm nước", "\\ce{[Cu(NH3)4]^2+},  \\ce{CuSO4.5H2O}"],
  ["Đồng vị, liên kết", "\\ce{^{14}_{6}C},  \\ce{^{235}_{92}U},  \\ce{CH2=CH2},  \\ce{CH#CH}"],
  ["Hằng số", "\\m{N_A \\approx 6,022 \\times 10^{23} mol^{-1}}"],
  ["Vật lý", "\\m{E = mc^2},  \\m{\\lambda = 5,5 \\times 10^{-7} m}"],
  ["Ký hiệu", "\\m{\\Delta T \\geq 0,5 °C},  \\m{x_i^2 \\ne \\pm \\infty}"],
];

const Science: React.FC = () => {
  const p = usePresets();
  return (
    <>
      <TextBlock qaId="title" text="Công thức khoa học" style={p.heading.style} color={C.text} x={MARGIN} y={130} width={INNER} />
      {FORMULAS.map(([label, f], i) => {
        const y = 260 + i * 205;
        return (
          <React.Fragment key={label}>
            <TextBlock text={label} style={p.label.style} color={C.dim} x={MARGIN} y={y} width={INNER} />
            <TextBlock qaId={label} text={f} style={{ ...p.heading.style, fontWeight: 500, fontSize: 72 }} minFontSize={44} maxLines={1} color={C.text} x={MARGIN} y={y + 50} width={INNER} height={135} valign="middle" />
          </React.Fragment>
        );
      })}
      <TextBlock qaId="inline" text="Mỗi năm, thực vật hấp thụ khoảng 120 tỷ tấn carbon dưới dạng \ce{CO2}; 1 mol \ce{CO2} chứa \m{6,022 \times 10^{23}} phân tử, còn 1 m³ không khí chỉ có chưa tới 1 g."
        style={{ ...p.body.style, fontSize: 56 }} color={C.text} x={MARGIN} y={2130} width={INNER} keepTogether={KEEP} />
    </>
  );
};

const NARRATION = `Mỗi ngày, Mặt Trời gửi tới Trái Đất nguồn năng lượng khổng lồ. Lá cây hấp thụ ánh sáng, hút nước từ rễ và lấy khí \\ce{CO2} từ không khí.
Phản ứng quang hợp tạo ra đường \\ce{C6H12O6} và khí oxy.`;
export const NARRATION_WORDS = estimateWordTimings(NARRATION, { start: 0.3 });
const NARRATION_KEEP = ["Mặt Trời", ...KEEP];

type SubtitleLook = "outline" | "plate" | "words";
const LOOKS: Record<SubtitleLook, Partial<SubtitleTrackProps>> = {
  outline: { outline: { color: "#000", width: 0.06 }, transition: { frames: 3 } },
  plate: { plate: { color: "rgba(0,0,0,0.72)" }, transition: { frames: 4, dy: 0.15 } },
  words: {
    outline: { color: "#000", width: 0.06 },
    wordColors: { past: "#fff", active: "#ffd23f", future: "#aeb8c4" },
  },
};

/** A busy, moving neutral background: subtitles must stay readable on light and dark. */
const Stripes: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <div style={{ position: "absolute", inset: "0 0 0 -1200px", transform: `translateX(${frame * 2}px)`, background: "repeating-linear-gradient(60deg, #dfe6ee 0 160px, #5b6f86 160px 320px, #20262e 320px 480px)" }} />
    </AbsoluteFill>
  );
};

const Subtitles: React.FC<{ look: SubtitleLook }> = ({ look }) => {
  const { width, height } = useVideoConfig();
  const p = usePresets();
  const rules = width > height ? SUBTITLE_RULES.horizontal : SUBTITLE_RULES.vertical;
  const cues = useMemo(() => buildCues(NARRATION_WORDS, { ...rules, keepTogether: NARRATION_KEEP }), [rules]);
  const safe = marginSafeArea(width, height, 0.1);
  return (
    <>
      <Stripes />
      <div style={{ position: "absolute", left: safe.left, top: safe.top, right: safe.right, bottom: safe.bottom, border: "3px dashed rgba(255,80,80,0.8)" }} />
      <SubtitleTrack cues={cues} preset={p.subtitle} safeArea={safe} color="#fff" keepTogether={NARRATION_KEEP} {...LOOKS[look]} />
    </>
  );
};

/** Reveal units and counting numbers. */
const Motion: React.FC = () => {
  const p = usePresets();
  const heading = { ...p.heading.style, fontSize: 92 };
  const block = (y: number, label: string, text: string, reveal: React.ComponentProps<typeof TextBlock>["reveal"], exit?: React.ComponentProps<typeof TextBlock>["exit"]) => (
    <>
      <TextBlock text={label} style={p.label.style} color={C.dim} x={MARGIN} y={y} width={INNER} />
      <TextBlock qaId={label} text={text} style={heading} color={C.text} x={MARGIN} y={y + 55} width={INNER} reveal={reveal} exit={exit} keepTogether={KEEP} />
    </>
  );
  return (
    <>
      <TextBlock qaId="title" text="Chuyển động chữ và số" style={p.heading.style} color={C.text} x={MARGIN} y={130} width={INNER} />
      {block(290, "từng từ", "Năng lượng của sự sống bắt đầu từ ánh sáng", { unit: "word", start: 6, duration: 14, each: 3, dy: 0.45, blur: 0.08 }, { unit: "word", start: 90, duration: 10, each: 1, dy: -0.3 })}
      {block(690, "từng dòng, có mặt nạ", "Mỗi chiếc lá trong khu rừng là một nhà máy", { unit: "line", start: 12, duration: 18, each: 6, dy: 1.45, mask: true, fade: false })}
      {block(1090, "từng chữ cái", "Quang hợp: \\ce{CO2} thành \\ce{O2}", { unit: "grapheme", start: 18, duration: 10, each: 1, scale: 0.6, easing: Easing.back.out })}
      <TextBlock text="số chạy, ô chữ số bằng nhau" style={p.label.style} color={C.dim} x={MARGIN} y={1420} width={INNER} />
      <AnimatedNumber qaId="count" from={0} to={1234567} start={10} duration={70} style={p.number.style} color={C.accent} x={MARGIN} y={1470} />
      <AnimatedNumber qaId="decimal" from={0} to={98.6} start={10} duration={70} format={{ decimals: 1, suffix: " %" }} style={p.number.style} color={C.warm} x={MARGIN} y={1730} />
      <AnimatedNumber qaId="compact" from={1000} to={2.5e9} start={10} duration={70} format={{ decimals: 1, notation: "compact" }} easing={Easing.expo.in} align="left" style={p.number.style} color={C.text} x={MARGIN} y={1990} />
    </>
  );
};

const staged = <P extends object>(Inner: React.FC<P>): React.FC<P> => {
  const Staged: React.FC<P> = (props) => <Stage><Inner {...props} /></Stage>;
  return Staged;
};
export const GlyphsDemo = staged(Glyphs);
export const LayoutDemo = staged(Layout);
export const ScienceDemo = staged(Science);
export const SubtitlesDemo = staged(Subtitles);
export const MotionDemo = staged(Motion);
