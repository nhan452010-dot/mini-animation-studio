import React from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { FONT_DISPLAY, FONT_SANS } from "../../src/typography/fonts";
import { ChemText } from "../../src/typography/ChemText";
import { tokens } from "../../src/tokens";

/**
 * Vietnamese typography board: every role of the CELESTIAL type scale at its real 1440-px size, a stacked-
 * diacritic stress test for both families, number formatting and the layout rules. Sizes come from
 * DESIGN_TOKENS.json (typography.scale1440), so the board cannot drift from the tokens.
 */
const S = tokens.typography.scale1440;
const C = tokens.typography.colors;

const Role: React.FC<{ u: number; name: string; spec: string; children: React.ReactNode }> = ({ u, name, spec, children }) => (
  <div style={{ marginBottom: 30 * u }}>
    <div style={{ fontFamily: FONT_SANS, fontSize: 22 * u, letterSpacing: 0.2 * 22 * u, color: "#8E94B8", marginBottom: 8 * u }}>
      {name.toUpperCase()} <span style={{ color: "#6B7092" }}>· {spec}</span>
    </div>
    {children}
  </div>
);

export const TypographyBoard: React.FC = () => {
  const { width, height } = useVideoConfig();
  const u = width / 1440;
  const px = (n: number) => n * u;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(180deg, #0E1433 0%, #1A2150 55%, #2A2558 100%)", color: C.onDark, fontFamily: FONT_SANS }}>
      <div style={{ position: "absolute", left: px(96), right: px(96), top: px(80) }}>
        <Role u={u} name="Kicker" spec={`${S.kicker.size}px · ${S.kicker.weight} · tracking ${S.kicker.tracking} · chữ hoa`}>
          <div style={{ fontSize: px(S.kicker.size), fontWeight: S.kicker.weight, letterSpacing: 0.32 * px(S.kicker.size), color: C.accentDark }}>VẬT LÝ · ÁNH SÁNG · QUỸ ĐẠO</div>
        </Role>
        <Role u={u} name="Tiêu đề chính" spec={`Cormorant Garamond ${S.mainTitle.size}px · ${S.mainTitle.weight}`}>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: px(S.mainTitle.size), fontWeight: S.mainTitle.weight, lineHeight: S.mainTitle.lineHeight }}>Bình minh trên mây</div>
        </Role>
        <Role u={u} name="Tiêu đề mục" spec={`Be Vietnam Pro ${S.sectionTitle.size}px · ${S.sectionTitle.weight}`}>
          <div style={{ fontSize: px(S.sectionTitle.size), fontWeight: S.sectionTitle.weight, lineHeight: S.sectionTitle.lineHeight }}>Quang hợp diễn ra ở đâu?</div>
        </Role>
        <div style={{ display: "flex", gap: px(70), alignItems: "flex-end" }}>
          <Role u={u} name="Số liệu" spec={`${S.numericData.size}px · ${S.numericData.weight} · tnum`}>
            <div style={{ fontSize: px(S.numericData.size), fontWeight: S.numericData.weight, lineHeight: 1, fontFeatureSettings: '"tnum" 1, "lnum" 1', letterSpacing: -0.02 * px(S.numericData.size) }}>
              299.792<span style={{ fontSize: px(44), fontWeight: 500, color: C.accentDark, marginLeft: px(12) }}>km/s</span>
            </div>
          </Role>
          <Role u={u} name="Nhấn mạnh" spec={`${S.highlight.size}px · ${S.highlight.weight}`}>
            <div style={{ fontSize: px(S.highlight.size), fontWeight: S.highlight.weight }}>
              <span style={{ background: "rgba(242,207,122,0.9)", color: "#1F2540", padding: `0 ${px(10)}px`, borderRadius: px(8) }}>gần 7,5 vòng</span>
            </div>
          </Role>
        </div>
        <Role u={u} name="Công thức" spec={`${S.formula.size}px · chỉ số dưới ${S.formula.subscriptScale}em`}>
          <div style={{ fontSize: px(S.formula.size), fontWeight: S.formula.weight }}>
            <ChemText text="6CO2 + 6H2O → C6H12O6 + 6O2" />
          </div>
        </Role>
        <Role u={u} name="Nhãn khoa học" spec={`${S.scientificLabel.size}px · ${S.scientificLabel.weight}`}>
          <div style={{ display: "flex", alignItems: "center", gap: px(16), fontSize: px(S.scientificLabel.size), fontWeight: S.scientificLabel.weight }}>
            <svg width={px(140)} height={px(40)}>
              <circle cx={px(14)} cy={px(26)} r={px(10)} fill="none" stroke="#F6E7C8" strokeWidth={px(2.4)} />
              <polyline points={`${px(24)},${px(22)} ${px(100)},${px(8)} ${px(136)},${px(8)}`} fill="none" stroke="#F6E7C8" strokeWidth={px(2.2)} />
            </svg>
            <span>Màng thylakoid: nơi diễn ra pha sáng</span>
          </div>
        </Role>
        <Role u={u} name="Kiểm tra dấu chồng · hai họ chữ" spec="dấu chồng không bị cắt">
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: px(86), fontWeight: 600, lineHeight: 1.25 }}>ẤM ẦU ẨN ẪU ẬT · ỨNG ỰC</div>
          <div style={{ fontSize: px(64), fontWeight: 600, lineHeight: 1.3, marginTop: px(6) }}>QUỸ ĐẠO · KỶ LỤC · ƯỚC MƠ</div>
          <div style={{ fontSize: px(46), fontWeight: 400, lineHeight: 1.4, marginTop: px(10), color: "#D9D6E8" }}>
            Những tia nắng đầu tiên chạm vào đồng cỏ, ươm vàng từng ngọn lá — ở đó, sự sống bắt đầu.
          </div>
        </Role>
        <Role u={u} name="Quy tắc" spec="áp dụng cho mọi video CELESTIAL">
          <div style={{ fontSize: px(38), lineHeight: 1.45, color: "#D9D6E8" }}>
            • Tối thiểu {tokens.typography.minimumSizePx1440}px @1440; kicker 34px chữ hoa là ngoại lệ.<br />
            • Số kiểu Việt: 384.400 km · 1,3 giây; số và đơn vị không tách dòng.<br />
            • Không đặt chữ trong 440px dưới cùng; nền rối dùng scrim mềm.
          </div>
        </Role>
      </div>
      {/* subtitle role in its real position: above the bottom safe area */}
      <div style={{ position: "absolute", left: px(96), right: px(96), bottom: px(440) }}>
        <div style={{ fontFamily: FONT_SANS, fontSize: px(22), letterSpacing: 0.2 * px(22), color: "#8E94B8", marginBottom: px(10) }}>
          PHỤ ĐỀ · {S.subtitle.size}px · {S.subtitle.weight} · ĐÚNG VỊ TRÍ, TRÊN VÙNG AN TOÀN
        </div>
        <div style={{ background: "rgba(10,12,36,0.62)", borderRadius: px(22), padding: `${px(18)}px ${px(30)}px`, fontSize: px(S.subtitle.size), fontWeight: S.subtitle.weight, lineHeight: S.subtitle.lineHeight, textAlign: "center" }}>
          Ánh nắng bạn thấy lúc này đã rời Mặt Trời khoảng 8{"\u00A0"}phút trước.
        </div>
      </div>
      {/* bottom safe area, drawn for reference */}
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: px(440), borderTop: `${px(2)}px dashed rgba(242,207,122,0.45)`, background: "repeating-linear-gradient(135deg, rgba(255,255,255,0.03) 0 18px, transparent 18px 36px)" }}>
        <div style={{ position: "absolute", left: px(96), top: px(24), fontSize: px(26), color: "rgba(242,207,122,0.7)", letterSpacing: 0.15 * px(26) }}>
          VÙNG AN TOÀN 440px · GIAO DIỆN NỀN TẢNG CHE KHUẤT
        </div>
        <div style={{ position: "absolute", right: px(96), bottom: px(46), fontSize: px(24), color: "#8E94B8" }}>CELESTIAL · Phase 01 · đề xuất, chờ duyệt · {width}×{height}</div>
      </div>
    </AbsoluteFill>
  );
};
