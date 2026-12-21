import React from "react";
import { AbsoluteFill } from "remotion";
import { FONT_DISPLAY, FONT_SANS } from "../../src/typography/fonts";

/** Shared ivory board chrome (title block + footer) used by the CELESTIAL reference boards. */
export const BoardFrame: React.FC<{ width: number; title: string; subtitle: string; footer: string; children: React.ReactNode }> = ({ width, title, subtitle, footer, children }) => {
  const u = width / 1440;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(180deg, #F4EEE2 0%, #ECE4D4 100%)", color: "#1F2540", fontFamily: FONT_SANS }}>
      <div style={{ position: "absolute", left: 80 * u, right: 80 * u, top: 70 * u }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 600, fontSize: 96 * u, lineHeight: 1 }}>{title}</div>
        <div style={{ fontWeight: 500, fontSize: 30 * u, letterSpacing: 0.24 * 30 * u, color: "#6B7390", marginTop: 14 * u }}>{subtitle}</div>
      </div>
      {children}
      <div style={{ position: "absolute", left: 80 * u, right: 80 * u, bottom: 46 * u, fontSize: 24 * u, color: "#6B7390", display: "flex", justifyContent: "space-between" }}>
        <span>{footer}</span>
        <span>CELESTIAL · Phase 01 · đề xuất, chờ duyệt</span>
      </div>
    </AbsoluteFill>
  );
};
