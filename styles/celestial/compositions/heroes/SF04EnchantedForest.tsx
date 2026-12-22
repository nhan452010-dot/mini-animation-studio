import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Terrain } from "../../src/env/Terrain";
import { Grass } from "../../src/env/Grass";
import { Motes } from "../../src/env/Motes";
import { ForestTrees, LightShafts, TreeSpec } from "../../src/env/Trees";
import { CinematicPost } from "../../src/post/CinematicPost";
import { CameraRig, Vec3 } from "../../src/camera/CameraRig";
import { Lumi } from "../../src/character/Lumi";
import { POSES } from "../../src/character/poses";
import { createNoise } from "../../src/lib/noise";
import { mulberry32 } from "../../src/lib/rng";

/**
 * SF04 — Enchanted Forest. Eye-level camera framed by dark foreground trunks; LUMI stands in a clearing,
 * reaching into a shaft of light; layered canopies dissolve into pooled green mist.
 */
const makeForestHeight = (seed = 5) => {
  const n = createNoise(seed);
  return (x: number, z: number) => 0.35 * n.fbm2(x * 0.06, z * 0.06, 3) + 0.08 * n.fbm2(x * 0.3, z * 0.3, 2) + Math.max(0, -z - 30) * 0.04;
};

export const SF04EnchantedForest: React.FC = () => {
  const { fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const time = frame / fps;
  const h = useMemo(() => makeForestHeight(5), []);
  const lumiPos: Vec3 = [0.9, h(0.9, -7.5), -7.5];
  const cam: Vec3 = [-0.4 + time * 0.03, h(-0.4, 4) + 1.05, 4 - time * 0.08];
  const target: Vec3 = [0.7, h(0.7, -7) + 2.6, -16];

  const trees = useMemo<TreeSpec[]>(() => {
    const rnd = mulberry32(44);
    const list: TreeSpec[] = [
      // foreground framing trunks
      { position: [-3.4, h(-3.4, 0.5), 0.5], height: 26, trunkRadius: 0.75, canopyRadius: 6, seed: 1, lean: 0.03 },
      { position: [4.2, h(4.2, -1.5), -1.5], height: 24, trunkRadius: 0.62, canopyRadius: 5.5, seed: 2, lean: -0.04 },
      // clearing edge
      { position: [-5.5, h(-5.5, -13), -13], height: 22, trunkRadius: 0.5, canopyRadius: 5, seed: 3 },
      { position: [5.8, h(5.8, -15), -15], height: 23, trunkRadius: 0.55, canopyRadius: 5.5, seed: 4 },
    ];
    for (let i = 0; i < 26; i++) {
      const z = -18 - rnd() * 70;
      const spread = 6 + (-z) * 0.35;
      let x = (rnd() * 2 - 1) * spread;
      if (Math.abs(x) < 3.5) x += Math.sign(x || 1) * 3.5;
      list.push({ position: [x, h(x, z), z], height: 18 + rnd() * 10, trunkRadius: 0.35 + rnd() * 0.3, canopyRadius: 4 + rnd() * 2.5, seed: 10 + i });
    }
    return list;
  }, [h]);

  const shafts = useMemo(
    () => [
      { origin: [3.0, 16.5, -17.6] as [number, number, number], width: 2.2, length: 21, intensity: 1.2 },
      { origin: [-1.2, 18, -18] as [number, number, number], width: 1.6, length: 24, intensity: 0.6 },
      { origin: [4.5, 18, -26] as [number, number, number], width: 2.0, length: 26, intensity: 0.5 },
      { origin: [-4, 18, -34] as [number, number, number], width: 2.4, length: 26, intensity: 0.45 },
    ],
    [],
  );

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B1F22" }}>
      <StudioCanvas gl={{ antialias: false }} camera={{ fov: 40, near: 0.05, far: 3000 }}>
        <CameraRig position={cam} target={target} fov={40} near={0.05} far={3000} />
        <CelestialWorld
          world="enchantedForest"
          overrides={{
            sunElevation: 58,
            sunAzimuth: 12,
            sunIntensity: 1.7,
            fogDensity: 0.022,
            fogHeightFalloff: 0.16,
            fogFarDistance: 80,
            ambientIntensity: 0.7,
            cloudShadow: { strength: 0.7, scale: 0.22, coverage: -0.25, drift: [0.15, 0.05] },
          }}
          shadowFocus={[lumiPos[0], lumiPos[1], lumiPos[2]]}
          shadowExtent={6}
        >
          <SkyDome radius={2500} cirrus={0} sunSize={1.2} sunIntensity={6} glowStrength={1.2} horizonBand={0.6} />
          <Terrain height={h} size={[260, 260]} center={[0, -80]} segments={[260, 260]} colors={["#2C4630", "#3F6038", "#6E8C4C"]} />
          <Grass
            height={h}
            region={[-30, -90, 30, 6]}
            count={130000}
            wedge={{ origin: [-0.4, 9], yawDeg: 4, halfAngleDeg: 24, near: 3, far: 70 }}
            focus={[cam[0], cam[2]]}
            densityFalloff={14}
            bladeHeight={[0.08, 0.22]}
            bladeWidth={0.02}
            colors={["#16281F", "#2F5232", "#7E9F58"]}
            translucency={0.35}
            translucencyColor="#D8F08A"
            hueJitter={0.25}
            windBase={0.05}
            gust={0.15}
          />
          <ForestTrees trees={trees} barkColors={["#241B22", "#4A3B3A", "#3F5E34"]} />
          <LightShafts shafts={shafts} color="#FFF1C4" intensity={1.0} floorY={-0.4} />
          <Lumi pose={POSES.reach} position={lumiPos} yaw={0.55} time={time} wind={0.25} showMote emblemGlow={1} />
          {/* fireflies + glowing spores pooled near the ground */}
          <Motes count={90} box={[-6, 0.3, -22, 6, 3.2, 2]} size={[0.03, 0.07]} color="#D9F59A" color2="#FFF0B8" intensity={5} rise={0.05} sway={0.35} seed={4} />
          <Motes count={160} box={[-14, 0.05, -60, 14, 0.6, -6]} size={[0.04, 0.09]} color="#BFF5D2" color2="#FFE9A8" intensity={3} rise={0.0} sway={0.08} seed={8} />
        </CelestialWorld>
        <CinematicPost
          bloomIntensity={1.0}
          bloomThreshold={0.7}
          bloomRadius={0.8}
          shadowTint="#2f6f6a"
          highlightTint="#ffe7b0"
          splitStrength={0.3}
          shadowLift={0.03}
          saturation={1.05}
          dof={{ focusDistance: 11.5, focusRange: 8, bokehScale: 2.2 }}
        />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
