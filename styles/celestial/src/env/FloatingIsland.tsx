import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { Grass } from "./Grass";

/**
 * Floating island: soft grassy dome on top, rounded earthy lip, and a tapering stratified rock keel.
 * Organic silhouette (irregular outline, vertical basalt-like fluting + horizontal ledges), matte
 * vertex-coloured Lambert with CELESTIAL rim + aerial perspective. Optional instanced grass on top.
 */
export type FloatingIslandProps = {
  position: [number, number, number];
  radius: number;
  /** Length of the rock keel below the lip. */
  depth?: number;
  topHeight?: number;
  seed?: number;
  rotation?: number;
  topColors?: [string, string];
  soilColor?: string;
  rockColors?: [string, string, string];
  grassCount?: number;
  grassColors?: [string, string, string];
  grassHeight?: [number, number];
  grassFocus?: [number, number];
  rim?: number;
  segments?: number;
};

export type IslandShape = {
  outline: (theta: number) => number;
  topY: (x: number, z: number) => number;
  inside: (x: number, z: number, margin?: number) => boolean;
};

export const makeIslandShape = (p: { position: [number, number, number]; radius: number; topHeight: number; seed: number; rotation: number }): IslandShape => {
  const n = createNoise(p.seed);
  const [cx, cy, cz] = p.position;
  const outline = (theta: number) => {
    const a = theta + p.rotation;
    return p.radius * (1 + 0.2 * n.fbm2(Math.cos(a) * 1.1 + 3.1, Math.sin(a) * 1.1 - 1.7, 3) + 0.06 * n.noise2(Math.cos(a) * 4 + 9, Math.sin(a) * 4));
  };
  const topY = (x: number, z: number) => {
    const dx = x - cx;
    const dz = z - cz;
    const r = Math.hypot(dx, dz);
    const R = outline(Math.atan2(dz, dx));
    const k = Math.min(1, r / R);
    return cy + p.topHeight * (1 - k * k) + n.fbm2(x * 0.12, z * 0.12, 3) * p.radius * 0.035 - Math.pow(k, 8) * p.radius * 0.05;
  };
  const inside = (x: number, z: number, margin = 0.92) => {
    const dx = x - cx;
    const dz = z - cz;
    return Math.hypot(dx, dz) < outline(Math.atan2(dz, dx)) * margin;
  };
  return { outline, topY, inside };
};

export const FloatingIsland: React.FC<FloatingIslandProps> = ({
  position,
  radius,
  depth = radius * 1.5,
  topHeight = radius * 0.12,
  seed = 1,
  rotation = 0,
  topColors = ["#6f8f4a", "#9fb35e"],
  soilColor = "#8a6a4c",
  rockColors = ["#6a5a72", "#a88a7c", "#e0c49c"],
  grassCount = 0,
  grassColors = ["#3d5a2c", "#6f9046", "#bccb72"],
  grassHeight = [0.12, 0.3],
  grassFocus,
  rim = 0.6,
  segments = 112,
}) => {
  const { atmo } = useCelestial();
  const shape = useMemo(() => makeIslandShape({ position, radius, topHeight, seed, rotation }), [position, radius, topHeight, seed, rotation]);

  const geometry = useMemo(() => {
    const n = createNoise(seed + 101);
    const [cx, cy, cz] = position;
    // ring profile: [radial factor of outline, y offset, kind]; kind 0 = top, 1 = lip, 2 = rock
    const rings: { f: number; y: number; kind: number; u: number }[] = [];
    const TOP = 12;
    for (let i = 0; i <= TOP; i++) rings.push({ f: (i / TOP) * 0.97, y: 0, kind: 0, u: 0 });
    const lip = radius * 0.09;
    rings.push({ f: 1.0, y: -lip * 0.35, kind: 1, u: 0 });
    rings.push({ f: 1.02, y: -lip, kind: 1, u: 0 });
    const ROCK = 28;
    for (let i = 1; i <= ROCK; i++) {
      const u = i / ROCK;
      // bulbous upper keel that narrows into an irregular, slightly bent root
      const f = 1.02 * Math.pow(1 - u, 0.85) * (1 + 0.1 * Math.sin(u * Math.PI)) + (i === ROCK ? 0 : 0.002);
      rings.push({ f, y: -lip - depth * Math.pow(u, 1.1), kind: 2, u });
    }
    const S = segments;
    const pos: number[] = [];
    const col: number[] = [];
    const c = new THREE.Color();
    const t0 = new THREE.Color(topColors[0]);
    const t1 = new THREE.Color(topColors[1]);
    const soil = new THREE.Color(soilColor);
    const r0 = new THREE.Color(rockColors[0]);
    const r1 = new THREE.Color(rockColors[1]);
    const r2 = new THREE.Color(rockColors[2]);
    rings.forEach((ring) => {
      for (let j = 0; j < S; j++) {
        const th = (j / S) * Math.PI * 2;
        const R = shape.outline(th);
        let r = R * ring.f;
        let y: number;
        const ct = Math.cos(th);
        const st = Math.sin(th);
        if (ring.kind === 0) {
          const x = cx + ct * r;
          const z = cz + st * r;
          y = shape.topY(x, z);
          const m = n.fbm2(x * 0.08, z * 0.08, 3) * 0.5 + 0.5;
          c.copy(t0).lerp(t1, THREE.MathUtils.smoothstep(m, 0.3, 0.75));
        } else {
          y = cy + ring.y;
          if (ring.kind === 2) {
            // chunky boulder masses + stratified overhanging ledges (sawtooth by height)
            const px = cx + ct * r;
            const pz = cz + st * r;
            const chunk = n.fbm3(px * (2.2 / radius), ring.y * (2.2 / radius), pz * (2.2 / radius), 3);
            const k = -ring.y * (4.5 / radius) + n.noise2(th * 1.5, seed) * 0.6;
            const frac = k - Math.floor(k);
            const ledge = 1 - THREE.MathUtils.smoothstep(frac, 0.0, 0.85);
            const flute = n.ridged2(th * 3.0 + seed, ring.y * 0.02, 2);
            r *= 1 + 0.22 * chunk + 0.07 * ledge * (1 - ring.u * 0.6) + 0.05 * (flute - 0.5);
            const stratum = Math.floor(k) % 2 === 0 ? 1 : 0;
            c.copy(r1).lerp(r2, (0.25 + 0.5 * stratum + 0.25 * ledge) * (1 - ring.u * 0.7));
            c.lerp(r0, THREE.MathUtils.smoothstep(ring.u, 0.3, 1.0) * 0.8);
            // moss / soil just below the lip
            c.lerp(soil, (1 - THREE.MathUtils.smoothstep(ring.u, 0.0, 0.08)) * 0.7);
          } else {
            c.copy(soil).lerp(t0, ring.f < 1.01 ? 0.45 : 0.1);
          }
        }
        let ox = 0;
        let oz = 0;
        if (ring.kind === 2) {
          const bend = Math.pow(ring.u, 1.5) * radius * 0.35;
          ox = n.noise2(ring.u * 1.3, seed * 0.7) * bend;
          oz = n.noise2(seed * 0.7, ring.u * 1.3 + 4) * bend;
          // split the lower keel into 2–3 hanging lobes
          r *= 1 + 0.32 * ring.u * Math.sin(th * 3 + seed + n.noise2(ring.u * 2, seed) * 1.5);
        }
        pos.push(cx + ox + ct * r, y, cz + oz + st * r);
        col.push(c.r, c.g, c.b);
      }
    });
    // tip vertex
    const tipIndex = pos.length / 3;
    pos.push(cx + n.noise2(1.3, seed * 0.7) * radius * 0.35, cy - lip - depth * 1.02, cz + n.noise2(seed * 0.7, 5.3) * radius * 0.35);
    col.push(r0.r * 0.8, r0.g * 0.8, r0.b * 0.8);
    const idx: number[] = [];
    for (let i = 0; i < rings.length - 1; i++) {
      for (let j = 0; j < S; j++) {
        const a = i * S + j;
        const b = i * S + ((j + 1) % S);
        const c2 = (i + 1) * S + j;
        const d = (i + 1) * S + ((j + 1) % S);
        idx.push(a, b, c2, b, d, c2);
      }
    }
    const last = (rings.length - 1) * S;
    for (let j = 0; j < S; j++) idx.push(last + j, last + ((j + 1) % S), tipIndex);
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    g.setIndex(idx);
    g.computeVertexNormals();
    return g;
  }, [shape, position, radius, depth, seed, segments, topColors, soilColor, rockColors]);

  const material = useMemo(
    () => patchCelestialMaterial(new THREE.MeshLambertMaterial({ vertexColors: true }), atmo, { rim, key: "island" }),
    [atmo, rim],
  );
  const exclude = useMemo(() => (x: number, z: number) => !shape.inside(x, z, 0.93), [shape]);
  const region = useMemo<[number, number, number, number]>(() => [position[0] - radius * 1.3, position[2] - radius * 1.3, position[0] + radius * 1.3, position[2] + radius * 1.3], [position, radius]);
  const focus = useMemo<[number, number]>(() => grassFocus ?? [position[0], position[2]], [grassFocus, position]);

  return (
    <group>
      <mesh geometry={geometry} material={material} castShadow receiveShadow />
      {grassCount > 0 && (
        <Grass
          height={shape.topY}
          region={region}
          count={grassCount}
          focus={focus}
          densityFalloff={radius * 3}
          bladeHeight={grassHeight}
          bladeWidth={0.03}
          colors={grassColors}
          exclude={exclude}
          seed={seed + 7}
          translucency={0.5}
          cloudShadow={false}
        />
      )}
    </group>
  );
};
