import React, { useMemo } from "react";
import { CelestialWorld, WorldOverrides } from "../world";
import { SkyDome } from "../env/SkyDome";
import { HeightFn, Terrain } from "../env/Terrain";
import { Grass, GrassProps } from "../env/Grass";
import { Mountains } from "../env/Mountains";
import { Stones } from "../env/Stones";
import { Motes } from "../env/Motes";

/** Position of LUMI's knoll in the meadow (x, z); pass to makeMeadowHeight. */
export const MEADOW_KNOLL: [number, number] = [0.9, -4.5];

export type GoldenMeadowSetProps = {
  height: HeightFn;
  /** Grass density centre, view wedge and count. Do not animate them: a change re-seeds the field and blades pop. */
  grassFocus: [number, number];
  grassWedge?: GrassProps["wedge"];
  grassCount?: number;
  /** Distance (m) over which blade density falls off around grassFocus. */
  grassFalloff?: number;
  /** Keep blades out of an area, e.g. a footpath. */
  grassExclude?: GrassProps["exclude"];
  grass?: boolean;
  shadowFocus?: [number, number, number];
  shadowExtent?: number;
  cloudShadowOffset?: [number, number];
  overrides?: WorldOverrides;
  motes?: { count: number; box: [number, number, number, number, number, number] };
  children?: React.ReactNode;
};

/**
 * Golden Meadow (Golden Dawn world): low sun, rolling grass, standing stones and two mountain ranges.
 * Shared by Prototype A / SF01 and the motion studies, so every shot of the place stays consistent.
 */
export const GoldenMeadowSet: React.FC<GoldenMeadowSetProps> = ({
  height,
  grassFocus,
  grassWedge = { origin: [-0.6, 13], yawDeg: 2, halfAngleDeg: 21, near: 6, far: 175 },
  grassCount = 420000,
  grassFalloff = 22,
  grassExclude,
  grass = true,
  shadowFocus = [0.9, 0, -4.5],
  shadowExtent = 4,
  cloudShadowOffset = [-23, 31],
  overrides,
  motes = { count: 260, box: [-8, 0.3, -16, 8, 4, 4] },
  children,
}) => {
  const stones = useMemo(
    () => [
      { position: [-9.5, height(-9.5, -24) + 0.6, -24] as [number, number, number], scale: [0.9, 2.6, 0.8] as [number, number, number], rotation: 0.3, seed: 41 },
      { position: [-7.6, height(-7.6, -26.5) + 0.4, -26.5] as [number, number, number], scale: [0.6, 1.6, 0.6] as [number, number, number], rotation: 1.2, seed: 42 },
      { position: [-11.2, height(-11.2, -27) + 0.3, -27] as [number, number, number], scale: [0.7, 1.1, 0.7] as [number, number, number], rotation: 2.2, seed: 43 },
      { position: [14, height(14, -48) + 0.6, -48] as [number, number, number], scale: [1.4, 3.4, 1.2] as [number, number, number], rotation: 0.8, seed: 44 },
    ],
    [height],
  );
  return (
    <CelestialWorld
      world="goldenDawn"
      overrides={{ sunElevation: 8.5, sunAzimuth: -6.5, fogDensity: 0.0028, fogFarDistance: 700, cloudShadow: { strength: 0.5, scale: 0.045, coverage: 0.05, drift: [0.8, 0.25], offset: cloudShadowOffset }, ...overrides }}
      shadowFocus={shadowFocus}
      shadowExtent={shadowExtent}
    >
      <SkyDome cirrus={0.15} sunSize={1.6} sunIntensity={10} glowStrength={1.1} horizonBand={0.7} cumulus={1} cumulusCoverage={0.42} cumulusScale={0.75} cumulusSeed={4} />
      <Terrain height={height} size={[700, 700]} center={[0, -300]} segments={[420, 420]} colors={["#6f8a48", "#8ea456", "#b5b86a"]} />
      {grass && (
        <Grass
          height={height}
          region={[-45, -170, 45, 9]}
          count={grassCount}
          wedge={grassWedge}
          exclude={grassExclude}
          focus={grassFocus}
          densityFalloff={grassFalloff}
          bladeHeight={[0.12, 0.34]}
          bladeWidth={0.022}
          colors={["#34502a", "#5f8040", "#a6b862"]}
          translucency={0.42}
          translucencyColor="#e8cf7c"
          hueJitter={0.3}
        />
      )}
      <Stones stones={stones} />
      <Mountains radius={[520, 1500]} arc={[-80, 80]} amplitude={210} scale={0.0026} segments={[480, 120]} colors={["#4d5d86", "#7f86a6"]} rim={1.5} sharpness={1.25} />
      <Mountains radius={[300, 520]} arc={[-70, 70]} amplitude={70} scale={0.006} seed={33} segments={[360, 60]} colors={["#56664f", "#6f7a6a"]} rim={1.2} sharpness={0.8} />
      {children}
      <Motes count={motes.count} box={motes.box} size={[0.025, 0.07]} intensity={5} />
    </CelestialWorld>
  );
};
