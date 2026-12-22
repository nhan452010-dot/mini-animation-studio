import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_DISPLAY, FONT_SANS } from "../../src/typography/fonts";
import { mulberry32 } from "../../src/lib/rng";

/**
 * SF12 — Editorial Motion Graphics (Vietnamese typography). A data-led explainer card in the CELESTIAL
 * type system: tracked kicker, Cormorant display title, a counting hero number in tabular figures, a
 * Sun → Earth light-path diagram with a travelling photon, stat rows, a highlight line and a subtitle bar
 * in the bottom safe area. Vietnamese number style: "." thousands, "," decimals.
 * Facts: c = 299 792 458 m/s (SI, exact); Earth–Moon mean distance ≈ 384 400 km → ≈ 1,28 s;
 * 1 au = 149 597 870,7 km → ≈ 499 s ≈ 8 phút 19 giây; equatorial circumference ≈ 40 075 km → ≈ 7,48 laps/s.
 */
const ease = Easing.bezier(0.22, 1, 0.36, 1);
const fmtVi = (n: number) => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");

export const SF12EditorialMotion: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const u = width / 1440;
  const fade = (from: number, dur = 18) => interpolate(frame, [from, from + dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  const count = interpolate(frame, [30, 78], [0, 299792], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) });
  const photon = interpolate(frame, [52, 112], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.quad) });
  const stars = React.useMemo(() => {
    const r = mulberry32(12);
    return Array.from({ length: 140 }, () => ({ x: r(), y: r() * 0.75, s: 0.6 + r() * 1.8, p: r() * 6.28 }));
  }, []);
  const twinkle = (p: number) => 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(frame * 0.09 + p));

  const pathY = 1190 * u;
  const x0 = 210 * u;
  const x1 = 1230 * u;
  const px = x0 + (x1 - x0) * photon;

  return (
    <AbsoluteFill style={{ background: "linear-gradient(180deg, #070A22 0%, #121848 38%, #2B2260 66%, #5A3A6E 86%, #8A5A6A 100%)", fontFamily: FONT_SANS }}>
      {/* star field + soft nebula glows (no emoji, no bitmaps) */}
      <svg width={width} height={height} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <radialGradient id="neb" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#8C7FC4" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#8C7FC4" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="sun" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFF6DA" />
            <stop offset="45%" stopColor="#FFD27A" />
            <stop offset="100%" stopColor="#FF9A4A" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="earth" cx="38%" cy="35%" r="70%">
            <stop offset="0%" stopColor="#9FE6E0" />
            <stop offset="55%" stopColor="#3F7BEA" />
            <stop offset="100%" stopColor="#1A1F4D" />
          </radialGradient>
          <linearGradient id="beam" x1="0" x2="1">
            <stop offset="0%" stopColor="#FFD27A" stopOpacity="0" />
            <stop offset="100%" stopColor="#FFE9B0" stopOpacity="0.9" />
          </linearGradient>
        </defs>
        <ellipse cx={1100 * u} cy={520 * u} rx={620 * u} ry={420 * u} fill="url(#neb)" />
        <ellipse cx={260 * u} cy={1900 * u} rx={700 * u} ry={380 * u} fill="url(#neb)" opacity={0.6} />
        {stars.map((s, i) => (
          <circle key={i} cx={s.x * width} cy={s.y * height} r={s.s * u} fill="#E8ECFF" opacity={twinkle(s.p) * 0.8} />
        ))}
        {/* light-path diagram */}
        <g opacity={fade(46, 16)}>
          <line x1={x0} y1={pathY} x2={x1} y2={pathY} stroke="#F2CF7A" strokeOpacity={0.28} strokeWidth={3 * u} strokeDasharray={`${10 * u} ${12 * u}`} />
          {Array.from({ length: 11 }, (_, i) => (
            <line key={i} x1={x0 + ((x1 - x0) * i) / 10} y1={pathY - 12 * u} x2={x0 + ((x1 - x0) * i) / 10} y2={pathY + 12 * u} stroke="#F2CF7A" strokeOpacity={0.35} strokeWidth={2 * u} />
          ))}
          <rect x={x0} y={pathY - 5 * u} width={Math.max(0, px - x0)} height={10 * u} rx={5 * u} fill="url(#beam)" />
          <circle cx={x0} cy={pathY} r={92 * u} fill="url(#sun)" />
          <circle cx={x1} cy={pathY} r={46 * u} fill="url(#earth)" />
          <circle cx={px} cy={pathY} r={16 * u} fill="#FFF6DA" opacity={photon > 0 && photon < 1 ? 1 : 0} />
          <circle cx={px} cy={pathY} r={40 * u} fill="#FFE9B0" opacity={photon > 0 && photon < 1 ? 0.25 : 0} />
        </g>
      </svg>

      {/* header */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, top: 210 * u, color: "#F7F1E3" }}>
        <div style={{ fontWeight: 600, fontSize: 34 * u, letterSpacing: 0.32 * 34 * u, color: "#F2CF7A", opacity: fade(6), transform: `translateY(${(1 - fade(6)) * 16 * u}px)` }}>VẬT LÝ · ÁNH SÁNG</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 600, fontSize: 156 * u, lineHeight: 1.06, marginTop: 22 * u, letterSpacing: "-0.01em", opacity: fade(12, 22), transform: `translateY(${(1 - fade(12, 22)) * 30 * u}px)`, filter: `blur(${(1 - fade(12, 22)) * 6 * u}px)` }}>
          Ánh sáng nhanh
          <br />
          đến mức nào?
        </div>
      </div>

      {/* hero number */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, top: 740 * u, color: "#F7F1E3", opacity: fade(28) }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 22 * u }}>
          <span style={{ fontWeight: 300, fontSize: 200 * u, lineHeight: 1, letterSpacing: "-0.02em", fontFeatureSettings: '"tnum", "lnum"' }}>{fmtVi(count)}</span>
          <span style={{ fontWeight: 500, fontSize: 64 * u, color: "#F2CF7A" }}>km/s</span>
        </div>
        <div style={{ fontWeight: 500, fontSize: 42 * u, marginTop: 14 * u, color: "#CFCBE6" }}>tốc độ ánh sáng trong chân không</div>
        <div style={{ fontWeight: 400, fontSize: 38 * u, marginTop: 6 * u, color: "#9F9AC0" }}>chính xác 299.792.458{"\u00A0"}m/s (định nghĩa SI)</div>
      </div>

      {/* diagram captions */}
      <div style={{ position: "absolute", left: 110 * u, top: 1300 * u, fontWeight: 500, fontSize: 40 * u, color: "#FFE3B0", opacity: fade(50) }}>Mặt Trời</div>
      <div style={{ position: "absolute", right: 110 * u, top: 1270 * u, fontWeight: 500, fontSize: 40 * u, color: "#BFE3FF", opacity: fade(50) }}>Trái Đất</div>

      {/* stat rows */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, top: 1390 * u, color: "#F7F1E3" }}>
        {[
          { v: "≈\u00A08\u00A0phút 19\u00A0giây", t: "từ Mặt Trời đến Trái Đất, cách trung bình ≈\u00A0149,6\u00A0triệu\u00A0km", f: 70 },
          { v: "≈\u00A01,3\u00A0giây", t: "từ Mặt Trăng đến Trái Đất, cách trung bình ≈\u00A0384.400\u00A0km", f: 80 },
        ].map((r) => (
          <div key={r.v} style={{ display: "flex", alignItems: "baseline", gap: 28 * u, padding: `${22 * u}px 0`, borderTop: `${2 * u}px solid rgba(242,207,122,0.22)`, opacity: fade(r.f), transform: `translateX(${(1 - fade(r.f)) * -30 * u}px)` }}>
            <span style={{ fontWeight: 600, fontSize: 64 * u, minWidth: 520 * u, fontFeatureSettings: '"tnum", "lnum"' }}>{r.v}</span>
            <span style={{ fontWeight: 400, fontSize: 40 * u, color: "#CFCBE6", lineHeight: 1.3 }}>{r.t}</span>
          </div>
        ))}
        <div style={{ marginTop: 26 * u, fontWeight: 600, fontSize: 46 * u, lineHeight: 1.3, opacity: fade(92) }}>
          Mỗi giây, ánh sáng đi được{" "}
          <span style={{ position: "relative", display: "inline-block", padding: `0 ${10 * u}px` }}>
            gần 7,5{"\u00A0"}vòng
            {/* the gold swipe carries its own dark text, so the phrase stays readable while it is only half covered */}
            <span style={{ position: "absolute", inset: 0, padding: `0 ${10 * u}px`, color: "#1F2540", background: "#F2CF7A", borderRadius: 8 * u, clipPath: `inset(0 ${(1 - fade(98, 14)) * 100}% 0 0)` }}>gần 7,5{"\u00A0"}vòng</span>
          </span> quanh Trái{"\u00A0"}Đất.
        </div>
      </div>

      {/* subtitle bar inside the bottom safe area */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, bottom: 440 * u, display: "flex", justifyContent: "center", opacity: fade(108) }}>
        <div style={{ background: "rgba(7,10,34,0.55)", borderRadius: 22 * u, padding: `${18 * u}px ${30 * u}px`, fontWeight: 500, fontSize: 54 * u, lineHeight: 1.35, color: "#F7F1E3", textAlign: "center", boxShadow: `0 0 ${60 * u}px rgba(7,10,34,0.35)` }}>
          Ánh nắng bạn thấy lúc này đã rời Mặt Trời khoảng 8{"\u00A0"}phút trước.
        </div>
      </div>

    </AbsoluteFill>
  );
};
