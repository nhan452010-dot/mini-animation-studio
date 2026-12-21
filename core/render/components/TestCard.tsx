import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { marginSafeArea, type SafeArea } from "../formats";
import { BARS_75, GRAY_ROW, GRAY_STEPS } from "../test-card-spec";
import { FrameCodeStrip } from "./FrameCodeStrip";
import { StudioCanvas, outputPixelRatio } from "./StudioCanvas";

/**
 * Neutral technical test card. Deliberately style-free (grays, standard 75 % color bars).
 *
 * It exercises the whole render path: 2D layout, text with Vietnamese diacritics, gradients
 * (banding check), gray steps (levels check), a Three.js scene with shadows and instancing
 * (WebGL load), continuous motion (frozen-frame check) and a frame code (dropped/duplicated
 * frame check). Everything is a pure function of the frame number.
 */
export interface TestCardProps extends Record<string, unknown> {
  label?: string;
  /** Number of instanced cubes in the 3D scene (WebGL load). */
  instances?: number;
  /** Draw shadow maps. */
  shadows?: boolean;
  showSafeAreas?: boolean;
  /** Extra safe area to visualise (e.g. a delivery platform's UI insets), in canvas pixels. */
  safeArea?: SafeArea;
  /** WebGL pixel ratio override; default follows the render scale. [1, 2] reproduces R3F's default (benchmarks). */
  dpr?: number | [number, number];
}


const mulberry32 = (seed: number) => () => {
  let t = (seed += 0x6d2b79f5);
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const timecode = (frame: number, fps: number) => {
  const totalSeconds = Math.floor(frame / fps);
  const ff = String(frame % fps).padStart(2, "0");
  const ss = String(totalSeconds % 60).padStart(2, "0");
  const mm = String(Math.floor(totalSeconds / 60) % 60).padStart(2, "0");
  const hh = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
  return `${hh}:${mm}:${ss}:${ff}`;
};

const NeutralScene: React.FC<{ t: number; instances: number; shadows: boolean }> = ({ t, instances, shadows }) => {
  const cubeGeo = useMemo(() => new THREE.BoxGeometry(0.12, 0.12, 0.12), []);
  const matrices = useMemo(() => {
    const rand = mulberry32(1234);
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const out: THREE.Matrix4[] = [];
    for (let i = 0; i < instances; i++) {
      const a = rand() * Math.PI * 2;
      const r = 2.2 + rand() * 2.6;
      q.setFromEuler(new THREE.Euler(rand() * 3, rand() * 3, rand() * 3));
      m.compose(new THREE.Vector3(Math.cos(a) * r, 0.06 + rand() * 0.25, Math.sin(a) * r), q, new THREE.Vector3(1, 1, 1));
      out.push(m.clone());
    }
    return out;
  }, [instances]);
  const camAngle = t * 0.35;
  return (
    <>
      <color attach="background" args={["#26262b"]} />
      <hemisphereLight args={["#f2f2f2", "#3a3a3a", 0.8]} />
      <directionalLight
        position={[4, 7, 3]}
        intensity={2.2}
        castShadow={shadows}
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
        shadow-camera-left={-6}
        shadow-camera-right={6}
        shadow-camera-top={6}
        shadow-camera-bottom={-6}
      />
      <group rotation={[0, -camAngle, 0]}>
        <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow={shadows}>
          <planeGeometry args={[14, 14]} />
          <meshStandardMaterial color="#5c5c63" roughness={0.95} />
        </mesh>
        <gridHelper args={[14, 28, "#8a8a92", "#45454b"]} position={[0, 0.002, 0]} />
        <mesh position={[0, 1 + Math.sin(t * 2) * 0.25, 0]} castShadow={shadows}>
          <sphereGeometry args={[0.7, 64, 32]} />
          <meshStandardMaterial color="#d4d4d8" roughness={0.5} />
        </mesh>
        <mesh position={[-1.9, 0.9, 0.4]} rotation={[t * 0.8, t * 1.1, 0]} castShadow={shadows}>
          <torusKnotGeometry args={[0.45, 0.16, 160, 24]} />
          <meshStandardMaterial color="#a1a1aa" roughness={0.3} metalness={0.2} />
        </mesh>
        <mesh position={[1.9, 0.55, -0.3]} rotation={[0, t * 0.6, 0]} castShadow={shadows}>
          <boxGeometry args={[1.1, 1.1, 1.1]} />
          <meshStandardMaterial color="#71717a" roughness={0.8} />
        </mesh>
        {instances > 0 ? (
          <instancedMesh
            args={[cubeGeo, undefined, instances]}
            castShadow={shadows}
            ref={(mesh) => {
              if (!mesh) return;
              matrices.forEach((mm, i) => mesh.setMatrixAt(i, mm));
              mesh.instanceMatrix.needsUpdate = true;
            }}
          >
            <meshStandardMaterial color="#b4b4bb" roughness={0.7} />
          </instancedMesh>
        ) : null}
      </group>
    </>
  );
};

export const TestCard: React.FC<TestCardProps> = ({
  label = "Core test card",
  instances = 4000,
  shadows = true,
  showSafeAreas = true,
  safeArea,
  dpr,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps, durationInFrames, id } = useVideoConfig();
  const t = frame / fps;
  // Layout units: v positions things vertically (1 px at 2560 tall), u sizes them, so the card
  // stays usable on non-9:16 canvases.
  const v = height / 2560;
  const u = Math.min(width / 1440, v);
  const progress = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  const viewport = { top: Math.round(height * 0.37), height: Math.round(height * 0.42) };
  const action = marginSafeArea(width, height, 0.05);
  const title = marginSafeArea(width, height, 0.1);
  const text: React.CSSProperties = { fontFamily: "DejaVu Sans, Arial, sans-serif", color: "#e4e4e7" };

  return (
    <AbsoluteFill style={{ background: "#18181b" }}>
      {/* Header */}
      <div style={{ position: "absolute", left: 160 * u, top: 280 * v, ...text }}>
        <div style={{ fontSize: 64 * u, fontWeight: 700, letterSpacing: 1 * u }}>{label.toUpperCase()}</div>
        <div style={{ fontSize: 34 * u, marginTop: 14 * u, color: "#a1a1aa" }}>
          {id} · {width}×{height} @ {fps} fps · pixel ratio {outputPixelRatio()}
        </div>
        <div style={{ fontSize: 56 * u, marginTop: 18 * u, fontFamily: "DejaVu Sans Mono, monospace" }}>
          {timecode(frame, fps)} · f{String(frame).padStart(4, "0")}
        </div>
        <div style={{ fontSize: 40 * u, marginTop: 18 * u }}>Tiếng Việt: Ắ Ằ Ẳ Ẵ Ặ · ơ ư đ · Kiểm tra dấu thanh</div>
      </div>

      {/* 75 % color bars, gray steps and a smooth ramp */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, top: 640 * v, height: 150 * u, display: "flex" }}>
        {BARS_75.map((c) => (
          <div key={c} style={{ flex: 1, background: c }} />
        ))}
      </div>
      <div
        style={{
          position: "absolute",
          left: GRAY_ROW.sideMargin * u,
          right: GRAY_ROW.sideMargin * u,
          top: GRAY_ROW.top * v,
          height: GRAY_ROW.height * u,
          display: "flex",
        }}
      >
        {GRAY_STEPS.map((g) => (
          <div key={g} style={{ flex: 1, background: `rgb(${g},${g},${g})` }} />
        ))}
      </div>
      <div
        style={{
          position: "absolute",
          left: 96 * u,
          right: 96 * u,
          top: 860 * v,
          height: 50 * u,
          background: "linear-gradient(90deg, #000000, #ffffff)",
        }}
      />

      {/* 3D viewport */}
      <div style={{ position: "absolute", left: 0, top: viewport.top, width, height: viewport.height }}>
        <StudioCanvas width={width} height={viewport.height} dpr={dpr} shadows={shadows} camera={{ position: [0, 3.2, 8.5], fov: 38 }}>
          <NeutralScene t={t} instances={instances} shadows={shadows} />
        </StudioCanvas>
      </div>

      {/* Continuous motion: sweep line + clock hand */}
      <div style={{ position: "absolute", left: 96 * u, right: 96 * u, top: 2060 * v, height: 36 * u, background: "#27272a" }}>
        <div style={{ position: "absolute", left: `${progress * 100}%`, top: 0, width: 8 * u, height: "100%", background: "#f4f4f5" }} />
      </div>
      <div
        style={{
          position: "absolute",
          left: width / 2 - 90 * u,
          top: 2140 * v,
          width: 180 * u,
          height: 180 * u,
          borderRadius: "50%",
          border: `${4 * u}px solid #71717a`,
        }}
      >
        <div
          style={{
            position: "absolute",
            left: 88 * u - 4 * u,
            top: 0,
            width: 8 * u,
            height: 88 * u,
            background: "#f4f4f5",
            transformOrigin: `50% 100%`,
            transform: `rotate(${(frame % fps) * (360 / fps)}deg)`,
          }}
        />
      </div>

      {showSafeAreas ? (
        <>
          <SafeOutline area={action} color="rgba(244,244,245,0.45)" border={3 * u} />
          <SafeOutline area={title} color="rgba(244,244,245,0.25)" border={3 * u} />
          {safeArea ? <SafeOutline area={safeArea} color="rgba(250,204,21,0.7)" border={4 * u} /> : null}
        </>
      ) : null}

      <FrameCodeStrip />
    </AbsoluteFill>
  );
};

const SafeOutline: React.FC<{ area: SafeArea; color: string; border: number }> = ({ area, color, border }) => (
  <div
    style={{
      position: "absolute",
      left: area.left,
      top: area.top,
      right: area.right,
      bottom: area.bottom,
      border: `${border}px dashed ${color}`,
      pointerEvents: "none",
    }}
  />
);
