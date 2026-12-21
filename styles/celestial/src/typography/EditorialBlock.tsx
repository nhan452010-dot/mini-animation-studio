import React from "react";
import { FONT_DISPLAY, FONT_SANS } from "./fonts";

/**
 * CELESTIAL editorial block for 9:16 (tokens authored at 1440 px width): kicker (tracked caps), display
 * title (Cormorant Garamond), body caption (Be Vietnam Pro) and an optional footnote. Sits inside the
 * bottom safe area (sides 96, bottom 440 @1440). Each line takes its own 0..1 reveal value.
 */
export type EditorialBlockProps = {
  width: number;
  kicker: string;
  title: string;
  caption?: React.ReactNode;
  note?: string;
  reveal: { kicker: number; title: number; caption: number; note?: number };
  bottom?: number;
  titleSize?: number;
  accent?: string;
  /** Optional soft gradient scrim (CSS colour) behind the block, for busy or bright backgrounds. */
  scrim?: string;
  children?: React.ReactNode;
};

export const EditorialBlock: React.FC<EditorialBlockProps> = ({ width, kicker, title, caption, note, reveal, bottom = 440, titleSize = 140, accent = "#C9B98F", scrim, children }) => {
  const u = width / 1440;
  return (
    <div style={{ position: "absolute", left: 96 * u, right: 96 * u, bottom: bottom * u, color: "#F4ECDD", zIndex: 0 }}>
      {scrim && (
        <div
          style={{
            position: "absolute",
            left: -96 * u,
            right: -96 * u,
            top: -160 * u,
            bottom: -bottom * u,
            zIndex: -1,
            background: `linear-gradient(180deg, transparent 0%, ${scrim} 30%, ${scrim} 100%)`,
            opacity: Math.max(reveal.title, reveal.caption),
          }}
        />
      )}
      <div style={{ fontFamily: FONT_SANS, fontWeight: 600, fontSize: 34 * u, letterSpacing: 0.32 * 34 * u, color: accent, opacity: reveal.kicker, transform: `translateY(${(1 - reveal.kicker) * 16 * u}px)` }}>{kicker}</div>
      <div
        style={{
          fontFamily: FONT_DISPLAY,
          fontWeight: 600,
          fontSize: titleSize * u,
          lineHeight: 1.08,
          marginTop: 18 * u,
          opacity: reveal.title,
          transform: `translateY(${(1 - reveal.title) * 28 * u}px)`,
          filter: `blur(${(1 - reveal.title) * 6 * u}px)`,
        }}
      >
        {title}
      </div>
      {caption && <div style={{ fontFamily: FONT_SANS, fontWeight: 400, fontSize: 42 * u, lineHeight: 1.42, marginTop: 22 * u, color: "#D9D6E8", opacity: reveal.caption }}>{caption}</div>}
      {children}
      {note && <div style={{ fontFamily: FONT_SANS, fontWeight: 400, fontSize: 38 * u, lineHeight: 1.35, marginTop: 24 * u, color: "#A9A6C4", opacity: reveal.note ?? reveal.caption, letterSpacing: 0.4 * u }}>{note}</div>}
    </div>
  );
};
