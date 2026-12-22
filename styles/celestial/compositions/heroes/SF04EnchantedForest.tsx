import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { CelestialWorld } from "../../src/world";
import { SkyDome } from "../../src/env/SkyDome";
import { Terrain } from "../../src/env/Terrain";
import { Grass } from "../../src/env/Grass";
import { Motes } from "../../src/env/Motes";
import { Ferns, fernPatches } from "../../src/env/Ferns";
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

/** Grass density centre: a fixed point on the camera path (see GrassProps.focus). */
const GRASS_FOCUS: [number, number] = [-0.36, 3.9];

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
    for (let i = 0; i < 46; i++) {
      const z = -18 - rnd() * 74;
      const spread = 5 + (-z) * 0.24;
      let x = (rnd() * 2 - 1) * spread;
      // keep the clearing open up to the mist, then let the far trunks close it off
      if (z > -52 && Math.abs(x) < 3.5) x += Math.sign(x || 1) * 3.5;
      list.push({ position: [x, h(x, z), z], height: 18 + rnd() * 10, trunkRadius: 0.35 + rnd() * 0.3, canopyRadius: 4 + rnd() * 2.5, seed: 10 + i });
    }
    return list;
  }, [h]);

  const ferns = useMemo(
    () =>
      fernPatches({
        height: h,
        seed: 21,
        size: [0.7, 1.25],
        patches: [
          // foreground corners, framing the clearing
          { center: [-1.0, -0.3], radius: 0.35, count: 4 },
          { center: [1.45, -1.5], radius: 0.35, count: 4 },
          { center: [-1.9, -5.2], radius: 0.8, count: 8 },
          // around the feet of the clearing's trunks
          { center: [3.0, -11.5], radius: 1.3, count: 14 },
          { center: [-2.7, -12], radius: 1.3, count: 14 },
          { center: [3.8, -19], radius: 2, count: 18 },
          { center: [-3.4, -20], radius: 2.2, count: 18 },
          { center: [0.6, -28], radius: 4.5, count: 34 },
          { center: [-5, -36], radius: 5, count: 30 },
          { center: [7, -38], radius: 5, count: 30 },
        ],
        exclude: (x, z) => Math.hypot(x - 0.9, z + 7.5) < 1.6,
      }),
    [h],
  );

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
            // far mist close to the horizon's cream, so the forest floor dissolves instead of ending on a line
            fogFar: "#C0DDB6",
            ambientIntensity: 0.7,
            cloudShadow: { strength: 0.7, scale: 0.22, coverage: -0.25, drift: [0.15, 0.05] },
          }}
          shadowFocus={[lumiPos[0], lumiPos[1], lumiPos[2]]}
          shadowExtent={6}
        >
          <SkyDome radius={2500} cirrus={0} sunSize={1.2} sunIntensity={6} glowStrength={1.2} horizonBand={0.6} />
          <Terrain height={h} size={[260, 260]} center={[0, -80]} segments={[260, 260]} colors={["#1B2F22", "#26422B", "#3C5C36"]} />
          <Grass
            height={h}
            region={[-30, -90, 30, 6]}
            count={260000}
            wedge={{ origin: [-0.4, 9], yawDeg: 4, halfAngleDeg: 24, near: 3, far: 70 }}
            focus={GRASS_FOCUS}
            densityFalloff={11}
            bladeHeight={[0.1, 0.3]}
            bladeWidth={0.016}
            colors={["#16281F", "#2F5232", "#7E9F58"]}
            translucency={0.35}
            translucencyColor="#D8F08A"
            hueJitter={0.25}
            windBase={0.05}
            gust={0.15}
          />
          <Ferns plants={ferns} wind={0.8} />
          <ForestTrees trees={trees} barkColors={["#4A3A3C", "#9A8468", "#6A8C4C"]} />
          <LightShafts shafts={shafts} color="#FFF1C4" intensity={1.0} floorY={-0.4} />
          {/* the shaft she reaches into, spilling onto her face and hand */}
          <pointLight position={[lumiPos[0] + 0.7, lumiPos[1] + 2.0, lumiPos[2] + 1.5]} color="#FFE6B0" intensity={7} distance={7} decay={1.6} />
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
