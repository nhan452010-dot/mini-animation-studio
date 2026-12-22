import React, { useMemo } from "react";
import { useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld, WorldOverrides } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Terrain, HeightFn } from "../../src/env/Terrain";
import { Grass } from "../../src/env/Grass";
import { Stones } from "../../src/env/Stones";
import { CumulusClouds } from "../../src/env/CumulusClouds";
import type { CumulusSpec } from "../../src/lib/cumulusVolume";
import { Sanctuary } from "../../src/env/Sanctuary";
import { AstralWater } from "../../src/env/AstralWater";
import { Crystals, CrystalSpec } from "../../src/env/Crystals";
import { Motes } from "../../src/env/Motes";
import { LightTrail } from "../../src/env/LightTrail";
import { Leaf } from "../../src/science/Leaf";
import { Molecule, MoleculeData } from "../../src/science/Molecule";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { createNoise } from "../../src/lib/noise";
import { LightingKey, WorldKey } from "../../src/tokens";
import glucoseJson from "../../data/molecules/glucose.json";
import { BoardFrame } from "./BoardFrame";

const BOARD_CLOUDS: CumulusSpec[] = [
  { base: [0.4, 1.2, 0], radius: 3, height: 3.6, shape: "bank", stretch: 1.6, seed: 24 },
  { base: [-8.5, 1.4, -10], radius: 2.4, height: 2.6, shape: "bank", stretch: 1.7, seed: 22 },
];

/**
 * Material board: the 10 CELESTIAL material families, each rendered in isolation with the real production
 * component and shader (no stand-ins), under the lighting preset the family is designed for. Still frame
 * at t = 1.5 s so animated materials (wind, ripples, flow) are mid-motion.
 */
const T = 1.5;
const glucose = glucoseJson as unknown as MoleculeData;

type Swatch = {
  key: string;
  vi: string;
  how: string;
  world: WorldKey;
  lighting?: LightingKey;
  overrides?: WorldOverrides;
  cam: { position: Vec3; target: Vec3; fov: number };
  post?: { exposure?: number; bloomIntensity?: number; bloomThreshold?: number };
  sky?: { stars?: number; milkyWay?: number; cirrus?: number };
  scene: React.ReactNode;
};

const useFlat = (amp = 0.06, seed = 3): HeightFn =>
  useMemo(() => {
    const n = createNoise(seed);
    return (x: number, z: number) => amp * n.fbm2(x * 0.3, z * 0.3, 3);
  }, [amp, seed]);

const SwatchCanvas: React.FC<{ s: Swatch; w: number; h: number }> = ({ s, w, h }) => (
  <StudioCanvas width={w} height={h} gl={{ antialias: false }} camera={{ fov: s.cam.fov, near: 0.02, far: 6000 }}>
    <CameraRig position={s.cam.position} target={s.cam.target} fov={s.cam.fov} near={0.02} far={6000} />
    <CelestialWorld world={s.world} lighting={s.lighting} overrides={s.overrides} shadowFocus={s.cam.target} shadowExtent={4} timeOffset={T}>
      <SkyDome radius={4000} cirrus={s.sky?.cirrus ?? 0.3} stars={s.sky?.stars ?? 0} milkyWay={s.sky?.milkyWay ?? 0} />
      {s.scene}
    </CelestialWorld>
    <CinematicPost exposure={s.post?.exposure ?? 1} bloomIntensity={s.post?.bloomIntensity ?? 0.8} bloomThreshold={s.post?.bloomThreshold ?? 0.75} />
  </StudioCanvas>
);

export const MaterialBoard: React.FC = () => {
  const { width } = useVideoConfig();
  const u = width / 1440;
  const flat = useFlat();
  const crystals = useMemo<CrystalSpec[]>(
    () => [
      { position: [0, 0, 0], height: 1.5, radius: 0.22, tilt: [0.05, 0.1], seed: 1 },
      { position: [0.32, 0, 0.1], height: 0.95, radius: 0.15, tilt: [0.25, -0.3], seed: 2 },
      { position: [-0.3, 0, 0.12], height: 1.1, radius: 0.16, tilt: [-0.3, 0.2], seed: 3 },
      { position: [0.12, 0, -0.28], height: 0.7, radius: 0.12, tilt: [0.1, 0.5], seed: 4 },
    ],
    [],
  );
  const waterCrystals = useMemo<CrystalSpec[]>(
    () => [
      { position: [-1.6, 0, -4], height: 2.6, radius: 0.35, tilt: [0.1, 0.1], seed: 5 },
      { position: [-1.1, 0, -3.7], height: 1.5, radius: 0.24, tilt: [-0.3, 0.2], seed: 6 },
      { position: [1.9, 0, -6], height: 3.0, radius: 0.4, tilt: [0.2, -0.2], seed: 7 },
    ],
    [],
  );
  const trail = useMemo(() => {
    const pts: [number, number, number][] = [];
    for (let i = 0; i < 40; i++) {
      const a = i / 39;
      pts.push([Math.sin(a * 5.5) * 0.9 * (1 - a * 0.4), -0.6 + a * 1.6, Math.cos(a * 5.5) * 0.5 - 0.5]);
    }
    return pts;
  }, []);

  const SW: Swatch[] = [
    {
      key: "celestialGrass", vi: "Cỏ thiên giới", how: "Instanced blades, ngọn trong mờ khi ngược sáng, gió", world: "goldenDawn",
      overrides: { sunElevation: 10, sunAzimuth: 8, fogDensity: 0.02 },
      cam: { position: [0, 0.32, 2.2], target: [0, 0.32, -3], fov: 34 },
      scene: (<><Terrain height={flat} size={[60, 60]} center={[0, -20]} segments={[60, 60]} /><Grass height={flat} region={[-4, -14, 4, 1.6]} count={60000} focus={[0, 2]} translucency={0.5} /></>),
    },
    {
      key: "softStone", vi: "Đá mềm", how: "Đá biến dạng noise, pháp tuyến mượt, wrap diffuse", world: "goldenDawn",
      overrides: { sunElevation: 22, sunAzimuth: 120, fogDensity: 0.01 },
      cam: { position: [1.6, 0.8, 2.6], target: [0, 0.3, 0], fov: 32 },
      scene: (<><Terrain height={flat} size={[60, 60]} center={[0, -20]} segments={[60, 60]} colors={["#6E6A5C", "#8F8A76", "#B4AD94"]} /><Stones stones={[{ position: [0, 0.1, 0], scale: [0.7, 0.5, 0.6], seed: 11 }, { position: [0.85, 0.02, 0.35], scale: [0.32, 0.24, 0.3], seed: 12 }, { position: [-0.8, 0.02, 0.2], scale: [0.4, 0.3, 0.36], seed: 13 }]} /></>),
    },
    {
      key: "ancientArchitecture", vi: "Kiến trúc cổ", how: "Đá ngà khía rãnh, vân hạt, vết loang, chỉ vàng", world: "ivorySanctuary",
      overrides: { sunElevation: 30, sunAzimuth: 60, fogDensity: 0.004 },
      cam: { position: [2.2, 2.2, 9.5], target: [0, 2.6, 0], fov: 34 },
      scene: <Sanctuary radius={8} />,
    },
    {
      key: "flowingCloth", vi: "Vải bay", how: "Áo choàng và cánh vải của LUMI bay theo gió", world: "goldenDawn",
      overrides: { sunElevation: 14, sunAzimuth: 150, fogDensity: 0.01 },
      cam: { position: [-0.9, 0.95, 1.9], target: [0, 0.72, 0], fov: 30 },
      scene: (<><Terrain height={flat} size={[60, 60]} center={[0, -20]} segments={[60, 60]} /><Lumi pose={POSES.turnToLight} position={[0, flat(0, 0), 0]} yaw={-0.7} time={T} wind={0.9} /></>),
    },
    {
      key: "atmosphericClouds", vi: "Mây khí quyển", how: "Mây thể tích tạc khối, bóng đổ thật, viền bạc", world: "celestialBlue",
      overrides: { sunElevation: 20, sunAzimuth: 20 },
      cam: { position: [0, 1.5, 16], target: [0, 3.2, 0], fov: 34 },
      scene: <CumulusClouds clouds={BOARD_CLOUDS} shadowColor="#8C94C6" ambientTop="#E6EDF8" silver={0.7} thickness={18} />,
    },
    {
      key: "mysticWater", vi: "Nước huyền ảo", how: "Phản chiếu, vòng gợn sóng, fresnel, quầng sáng", world: "astralNight",
      overrides: { sunElevation: 30, sunAzimuth: 160, sunIntensity: 1.3, sunColor: "#C8D2FF", ambientIntensity: 1.25 },
      cam: { position: [0.3, 0.7, 3.5], target: [0, 0.9, -6], fov: 36 },
      sky: { stars: 1, milkyWay: 1 },
      scene: (<><AstralWater ripple={[0, -1.5]} /><Crystals crystals={waterCrystals} /></>),
    },
    {
      key: "luminousCrystal", vi: "Pha lê phát sáng", how: "Lăng trụ nhiều mặt, lõi phát sáng, viền fresnel", world: "astralNight",
      overrides: { sunElevation: 30, sunAzimuth: 160, sunIntensity: 1.3, sunColor: "#C8D2FF", ambientIntensity: 1.25 },
      cam: { position: [0.6, 0.7, 2.6], target: [0, 0.62, 0], fov: 32 },
      sky: { stars: 1, milkyWay: 0.6 },
      scene: (<><Terrain height={flat} size={[60, 60]} center={[0, -20]} segments={[60, 60]} colors={["#141A34", "#1E2748", "#2E3A66"]} /><Crystals crystals={crystals} /></>),
    },
    {
      key: "organicTranslucency", vi: "Mô trong mờ", how: "Ánh sáng xuyên phiến lá, gân lá, vân ô lưới", world: "enchantedForest",
      overrides: { sunElevation: 34, sunAzimuth: 12 },
      cam: { position: [0.05, 0.12, 1.55], target: [0, 0.2, 0], fov: 32 },
      sky: { cirrus: 0 },
      scene: <Leaf position={[-0.62, -0.12, 0]} rotation={[-0.35, 0.25, -1.1]} length={1.6} width={0.74} time={T} colors={{ blade: "#2E6A30", transmit: "#8CC83A", vein: "#E6EE9A", edge: "#6A8A2A" }} />,
    },
    {
      key: "scientificMolecules", vi: "Phân tử khoa học", how: "Nguyên tử thuỷ tinh phát sáng, toạ độ RDKit", world: "astralNight", lighting: "scientificMacro",
      cam: { position: [0, 0, 5], target: [0, 0, 0], fov: 32 },
      sky: { stars: 1, milkyWay: 0.4 },
      scene: <Molecule data={glucose} scale={0.42} rotation={[0.5, 0.4, 0.1]} opacity={0.8} coreGlow={1.5} />,
    },
    {
      key: "livingEnergy", vi: "Năng lượng sống", how: "Hạt sáng cộng dồn, vệt sáng, dòng chảy", world: "astralNight",
      overrides: { sunElevation: 20, sunAzimuth: 160, sunIntensity: 1.0, ambientIntensity: 1.0 },
      cam: { position: [0, 0.2, 3.2], target: [0, 0.2, -0.4], fov: 34 },
      post: { bloomIntensity: 1.1, bloomThreshold: 0.6 },
      sky: { stars: 1, milkyWay: 0.8 },
      scene: (<><LightTrail points={trail} eye={[0, 0.2, 3.2]} width={0.08} color="#FFE6A8" intensity={1.8} /><Motes count={160} box={[-1.6, -1, -2, 1.6, 1.4, 0.6]} size={[0.03, 0.08]} color="#FFF0B8" color2="#BFF4EE" intensity={5} seed={9} /></>),
    },
  ];

  const cw = 600 * u;
  const ch = 300 * u;
  return (
    <BoardFrame width={width} title="Chất liệu" subtitle="MATERIAL BOARD · 10 HỌ CHẤT LIỆU · COMPONENT THẬT" footer="Mỗi ô dựng bằng component và shader dùng trong cảnh thật">
      <div style={{ position: "absolute", left: 80 * u, top: 240 * u, display: "grid", gridTemplateColumns: `${cw}px ${cw}px`, columnGap: 80 * u, rowGap: 30 * u }}>
        {SW.map((s) => (
          <div key={s.key}>
            <div style={{ width: cw, height: ch, borderRadius: 18 * u, overflow: "hidden", boxShadow: `0 ${6 * u}px ${24 * u}px rgba(31,37,64,0.18)` }}>
              <SwatchCanvas s={s} w={cw} h={ch} />
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginTop: 10 * u }}>
              <span style={{ fontWeight: 600, fontSize: 34 * u }}>{s.vi}</span>
              <span style={{ fontSize: 22 * u, color: "#6B7390" }}>{s.key}</span>
            </div>
            <div style={{ fontSize: 23 * u, color: "#3A4060", marginTop: 2 * u }}>{s.how}</div>
          </div>
        ))}
      </div>
    </BoardFrame>
  );
};
