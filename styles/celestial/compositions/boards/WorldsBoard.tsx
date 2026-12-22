import React from "react";
import { useVideoConfig } from "remotion";
import { tokens, WorldKey } from "../../src/tokens";
import { BoardFrame } from "./BoardFrame";

/**
 * Six-world board: the colour script of each CELESTIAL world straight from DESIGN_TOKENS.json — sky ramp,
 * sun, fog, palette — with its emotional role and the hero frames that render it. The left card is a token
 * swatch (sky ramp + sun + fog band), not artwork; the rendered worlds are the hero frames listed.
 */
const ROWS: { key: WorldKey; feel: string; role: string; heroes: string }[] = [
  { key: "goldenDawn", feel: "hy vọng · khám phá · kỳ diệu", role: "Mở đầu, gợi tò mò", heroes: "SF01 · SF08" },
  { key: "celestialBlue", feel: "tò mò · tri thức · thám hiểm", role: "Giải thích, khám phá", heroes: "SF03 · SF06" },
  { key: "enchantedForest", feel: "sự sống · thiên nhiên · bí ẩn", role: "Sinh học, sự sống", heroes: "SF04 · SF11" },
  { key: "astralNight", feel: "vô tận · tĩnh lặng · chiêm nghiệm", role: "Vũ trụ, khoa học vi mô", heroes: "SF07 · SF09 · SF10 · SF12" },
  { key: "crimsonHorizon", feel: "căng thẳng · chuyển hoá · cao trào", role: "Cao trào, bước ngoặt", heroes: "SF02" },
  { key: "ivorySanctuary", feel: "sáng tỏ · thấu hiểu · kết lời", role: "Kết luận, tóm tắt", heroes: "SF05" },
];

export const WorldsBoard: React.FC = () => {
  const { width } = useVideoConfig();
  const u = width / 1440;
  const px = (n: number) => n * u;
  return (
    <BoardFrame width={width} title="Sáu thế giới" subtitle="WORLD BOARD · BẢNG MÀU VÀ VAI TRÒ CẢM XÚC" footer="Màu lấy trực tiếp từ DESIGN_TOKENS.json">
      <div style={{ position: "absolute", left: px(80), right: px(80), top: px(250) }}>
        {ROWS.map((r) => {
          const w = tokens.worlds[r.key];
          const chips = [...w.primary, ...w.secondary, ...w.accent, ...w.shadow];
          return (
            <div key={r.key} style={{ display: "flex", gap: px(44), marginBottom: px(38), alignItems: "center" }}>
              <div
                style={{
                  position: "relative",
                  width: px(400),
                  height: px(300),
                  borderRadius: px(18),
                  overflow: "hidden",
                  flexShrink: 0,
                  background: `linear-gradient(180deg, ${w.sky.zenith} 0%, ${w.sky.upper} 45%, ${w.sky.horizon} 78%, ${w.fog.near} 79%, ${w.fog.far} 100%)`,
                  boxShadow: `0 ${px(6)}px ${px(24)}px rgba(31,37,64,0.18)`,
                }}
              >
                <div style={{ position: "absolute", left: px(250), top: px(150), width: px(160), height: px(160), marginLeft: px(-80), marginTop: px(-80), borderRadius: "50%", background: `radial-gradient(circle, ${w.sky.sunCore} 0%, ${w.sky.sunCore} 14%, ${w.sky.sunGlow} 30%, transparent 70%)` }} />
                <div style={{ position: "absolute", left: 0, right: 0, top: px(222), height: px(26), background: `linear-gradient(90deg, ${w.fog.far}, ${w.fog.sunward} 60%, ${w.fog.far})`, opacity: 0.8, filter: `blur(${px(6)}px)` }} />
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ display: "flex", alignItems: "baseline", gap: px(18) }}>
                  <span style={{ fontWeight: 600, fontSize: px(44) }}>{w.nameVi}</span>
                  <span style={{ fontSize: px(24), color: "#6B7390" }}>{w.id} · {w.name}</span>
                </div>
                <div style={{ fontSize: px(28), color: "#3A4060", marginTop: px(6) }}>{r.feel}</div>
                <div style={{ display: "flex", gap: px(12), marginTop: px(18) }}>
                  {chips.map((c, i) => (
                    <div key={i} style={{ width: px(52), height: px(52), borderRadius: "50%", background: c, border: "1px solid rgba(0,0,0,0.12)" }} />
                  ))}
                </div>
                <div style={{ fontSize: px(26), color: "#3A4060", marginTop: px(16) }}>
                  Vai trò: {r.role}
                </div>
                <div style={{ fontSize: px(24), color: "#8A6A2A", marginTop: px(4) }}>
                  Ánh sáng: {w.light.preset} · Khung hero: {r.heroes}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </BoardFrame>
  );
};
