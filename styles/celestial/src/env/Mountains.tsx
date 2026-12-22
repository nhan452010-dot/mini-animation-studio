import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { useStable } from "../lib/useStable";

export type MountainsProps = {
  center?: [number, number];
  radius?: [number, number]; // inner, outer
  /** Angular coverage in degrees (0 = -Z). */
  arc?: [number, number];
  amplitude?: number;
  baseHeight?: number;
  scale?: number;
  seed?: number;
  colors?: [string, string];
  segments?: [number, number];
  sharpness?: number;
  rim?: number;
};

/** Distant organic ridgelines (ridged multifractal), softened so silhouettes stay painterly. */
export const Mountains: React.FC<MountainsProps> = ({
  center: centerProp = [0, 0],
  radius: radiusProp = [380, 1100],
  arc: arcProp = [-75, 75],
  amplitude = 150,
  baseHeight = -8,
  scale = 0.0042,
  seed = 21,
  colors: colorsProp = ["#6f7f9e", "#b8a9a6"],
  segments: segmentsProp = [360, 90],
  sharpness = 1.0,
  rim = 0.8,
}) => {
  const center = useStable(centerProp);
  const radius = useStable(radiusProp);
  const arc = useStable(arcProp);
  const colors = useStable(colorsProp);
  const segments = useStable(segmentsProp);
  const { atmo } = useCelestial();
  const geometry = useMemo(() => {
    const n = createNoise(seed);
    const [aS, rS] = segments;
    const positions: number[] = [];
    const cols: number[] = [];
    const idx: number[] = [];
    const c0 = new THREE.Color(colors[0]);
    const c1 = new THREE.Color(colors[1]);
    const tmp = new THREE.Color();
    for (let j = 0; j <= rS; j++) {
      const rt = j / rS;
      const r = radius[0] + (radius[1] - radius[0]) * Math.pow(rt, 1.3);
      for (let i = 0; i <= aS; i++) {
        const a = THREE.MathUtils.degToRad(arc[0] + (arc[1] - arc[0]) * (i / aS));
        const x = center[0] + Math.sin(a) * r;
        const z = center[1] - Math.cos(a) * r;
        // soft ridges: low-octave ridged noise blended with broad domes (painterly, never spiky)
        const ridge = n.ridged2(x * scale, z * scale, 3);
        const dome = n.fbm2(x * scale, z * scale, 4) * 0.5 + 0.5;
        const broad = n.fbm2(x * scale * 0.35 + 11, z * scale * 0.35, 3) * 0.5 + 0.5;
        const rise = THREE.MathUtils.smoothstep(rt, 0.0, 0.45);
        const body = Math.pow(dome, 2.2) * 1.3 + Math.pow(ridge, 3.0) * 0.25 * sharpness + Math.pow(broad, 1.6) * 0.45;
        const h = baseHeight + amplitude * rise * body * (0.45 + 0.55 * rt);
        positions.push(x, h, z);
        tmp.copy(c0).lerp(c1, THREE.MathUtils.clamp((h - baseHeight) / (amplitude * 0.9), 0, 1));
        cols.push(tmp.r, tmp.g, tmp.b);
      }
    }
    for (let j = 0; j < rS; j++) {
      for (let i = 0; i < aS; i++) {
        const a = j * (aS + 1) + i;
        const b = a + aS + 1;
        idx.push(a, b, a + 1, b, b + 1, a + 1);
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3));
    g.setIndex(idx);
    g.computeVertexNormals();
    return g;
  }, [center, radius, arc, amplitude, baseHeight, scale, seed, colors, segments, sharpness]);
  const material = useMemo(
    () => patchCelestialMaterial(new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), atmo, { rim, key: "mountains" }),
    [atmo, rim],
  );
  return <mesh geometry={geometry} material={material} />;
};
