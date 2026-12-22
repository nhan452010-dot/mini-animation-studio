import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { Grass } from "./Grass";
import { makeStoneGeometry } from "./Stones";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { mulberry32 } from "../lib/rng";
import { useStable } from "../lib/useStable";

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
  /** Hanging rock spires under the keel (breaks the single-cone silhouette). */
  spires?: number;
  /** Small floating rock fragments with mossy tops around/below the island (scale cue). */
  satellites?: number;
  /** Cast/receive shadow-map shadows (turn off for distant islands outside the shadow frustum). */
  shadows?: boolean;
  /** Strength of the procedural rock relief (ledges, blocks, grain) on the keel; 0 turns it off. */
  rockBump?: number;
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
  position: positionProp,
  radius,
  depth = radius * 1.5,
  topHeight = radius * 0.12,
  seed = 1,
  rotation = 0,
  topColors: topColorsProp = ["#6f8f4a", "#9fb35e"],
  soilColor = "#8a6a4c",
  rockColors: rockColorsProp = ["#6a5a72", "#a88a7c", "#e0c49c"],
  grassCount = 0,
  grassColors: grassColorsProp = ["#3d5a2c", "#6f9046", "#bccb72"],
  grassHeight: grassHeightProp = [0.12, 0.3],
  grassFocus: grassFocusProp,
  rim = 0.6,
  segments = 112,
  spires = 5,
  satellites = 6,
  shadows = true,
  rockBump = 0.35,
}) => {
  const position = useStable(positionProp);
  const topColors = useStable(topColorsProp);
  const rockColors = useStable(rockColorsProp);
  const grassColors = useStable(grassColorsProp);
  const grassHeight = useStable(grassHeightProp);
  const grassFocus = useStable(grassFocusProp);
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

  const extras = useMemo(() => {
    const rnd = mulberry32(seed * 977 + 13);
    const [cx, cy, cz] = position;
    const lip = radius * 0.09;
    const rockA = new THREE.Color(rockColors[0]);
    const rockB = new THREE.Color(rockColors[1]);
    const rockC = new THREE.Color(rockColors[2]);
    const moss = new THREE.Color(topColors[0]);
    const soil = new THREE.Color(soilColor);
    const parts: THREE.BufferGeometry[] = [];
    const paint = (g: THREE.BufferGeometry, mode: "spire" | "sat") => {
      const p = g.attributes.position as THREE.BufferAttribute;
      const cols = new Float32Array(p.count * 3);
      const c = new THREE.Color();
      for (let i = 0; i < p.count; i++) {
        const y = p.getY(i);
        if (mode === "spire") {
          // light stratified rock at the root, darker toward the hanging tip
          const k = THREE.MathUtils.clamp(y * 0.5 + 0.5, 0, 1);
          c.copy(rockA).lerp(rockB, k).lerp(rockC, Math.max(0, k - 0.6) * 1.2);
        } else {
          c.copy(rockA).lerp(rockB, THREE.MathUtils.clamp(y + 0.6, 0, 1));
          if (y > 0.18) c.copy(soil).lerp(moss, THREE.MathUtils.smoothstep(y, 0.2, 0.36));
        }
        cols[i * 3] = c.r;
        cols[i * 3 + 1] = c.g;
        cols[i * 3 + 2] = c.b;
      }
      g.setAttribute("color", new THREE.BufferAttribute(cols, 3));
      return g;
    };
    for (let i = 0; i < spires; i++) {
      const a = rnd() * Math.PI * 2;
      const u = 0.18 + rnd() * 0.3; // keel parameter where the spire roots
      const keelR = shape.outline(a) * 1.02 * Math.pow(1 - u, 0.85) * 0.55;
      const len = depth * (0.35 + rnd() * 0.35);
      const w = radius * (0.08 + rnd() * 0.07);
      const g = makeStoneGeometry(seed * 31 + i, 4, 0.3, false);
      g.scale(w, len * 0.5, w * (0.8 + rnd() * 0.4));
      // taper toward the hanging tip
      const p = g.attributes.position as THREE.BufferAttribute;
      for (let k = 0; k < p.count; k++) {
        const t = THREE.MathUtils.clamp(0.5 - p.getY(k) / len, 0, 1);
        const s = 1 - 0.75 * t * t;
        p.setXYZ(k, p.getX(k) * s, p.getY(k), p.getZ(k) * s);
      }
      g.computeVertexNormals();
      paint(g, "spire");
      g.rotateY(rnd() * Math.PI);
      g.translate(cx + Math.cos(a) * keelR, cy - lip - depth * u - len * 0.42, cz + Math.sin(a) * keelR);
      parts.push(g);
    }
    for (let i = 0; i < satellites; i++) {
      const a = rnd() * Math.PI * 2;
      const dist = shape.outline(a) * (1.06 + rnd() * 0.45);
      const s = radius * (0.05 + rnd() * rnd() * 0.1);
      const g = makeStoneGeometry(seed * 53 + i, 3, 0.38, false);
      const p = g.attributes.position as THREE.BufferAttribute;
      // flat mossy top, tapering rocky underside
      for (let k = 0; k < p.count; k++) {
        let y = p.getY(k);
        if (y > 0.25) y = 0.25 + (y - 0.25) * 0.15;
        const sx = y < 0 ? 1 + y * 0.3 : 1;
        p.setXYZ(k, p.getX(k) * sx, y < 0 ? y * 1.25 : y, p.getZ(k) * sx);
      }
      g.computeVertexNormals();
      paint(g, "sat");
      g.scale(s, s, s);
      g.rotateY(rnd() * Math.PI * 2);
      g.translate(cx + Math.cos(a) * dist, cy - lip - depth * (0.04 + rnd() * 0.4), cz + Math.sin(a) * dist);
      parts.push(g);
    }
    return parts.length ? mergeGeometries(parts) : null;
  }, [seed, position, radius, depth, shape, spires, satellites, rockColors, topColors, soilColor]);

  const material = useMemo(
    () =>
      patchCelestialMaterial(new THREE.MeshLambertMaterial({ vertexColors: true }), atmo, {
        rim,
        key: "island",
        hooks: {
          uniforms: { uRockScale: { value: 6 / radius }, uRockBump: { value: rockBump } },
          fragmentHead: /* glsl */ `
          uniform float uRockScale;
          uniform float uRockBump;
          // stratum coordinate: horizontal bedding planes, gently warped
          float rockStratum(vec3 p) { return p.y * 1.5 + snoise(vec3(p.x * 0.12, 0.0, p.z * 0.12)) * 0.8 + snoise(vec3(3.7, p.y * 0.45, 1.3)) * 1.3 + snoise(p * vec3(0.5, 0.25, 0.5)) * 0.35; }
          // how strongly a bed's lip shows here: beds weather out and reappear along the wall
          float rockLip(vec3 p) { return smoothstep(-0.05, 0.75, snoise(vec3(p.x * 0.45, floor(rockStratum(p)) * 3.1, p.z * 0.45))); }
          // relief height: sawtooth ledges (sharp lip, sloping face), chunky blocks, fine grain
          float rockHeight(vec3 p) {
            float f = fract(rockStratum(p));
            float ledge = smoothstep(0.0, 0.2, f) * (1.0 - f);
            float chunk = snoise(p * vec3(0.9, 0.6, 0.9)) * 0.6 + snoise(p * 2.3) * 0.1;
            return ledge * 0.45 * mix(0.08, 0.85, rockLip(p)) + chunk * 0.22 + snoise(p * 7.0) * 0.025;
          }`,
          // procedural bump on the rock walls: the faceted keel reads as layered, weathered stone up close
          fragmentNormal: /* glsl */ `
          {
            vec3 wn = normalize(vCWorldNormal);
            float wallN = 1.0 - smoothstep(0.5, 0.8, wn.y);
            if (wallN > 0.001 && uRockBump > 0.0) {
              vec3 wp = vCWorldPos * uRockScale;
              float e = 0.03;
              float h0 = rockHeight(wp);
              vec3 g = vec3(rockHeight(wp + vec3(e, 0.0, 0.0)) - h0, rockHeight(wp + vec3(0.0, e, 0.0)) - h0, rockHeight(wp + vec3(0.0, 0.0, e)) - h0) / e;
              g -= wn * dot(g, wn);
              vec3 gv = (viewMatrix * vec4(g, 0.0)).xyz;
              normal = normalize(normal - gv * uRockBump * wallN);
            }
          }`,
          // world-space strata bands, grain and fine cracks on the rock walls (tops keep their grass colour)
          fragmentFinal: /* glsl */ `
          {
            vec3 wp = vCWorldPos * uRockScale;
            vec3 nrm = normalize(vCWorldNormal);
            float wall = 1.0 - smoothstep(0.5, 0.8, nrm.y);
            float strata = snoise(vec3(wp.x * 0.12, wp.y * 1.7, wp.z * 0.12)) * 0.5 + 0.5;
            float grain = snoise(wp * 2.8) * 0.5 + 0.5;
            float crack = 1.0 - smoothstep(0.0, 0.035, abs(snoise(wp * vec3(0.7, 0.22, 0.7))));
            // occlusion tucked under each ledge lip
            float under = mix(1.0 - 0.14 * rockLip(wp), 1.0, smoothstep(0.0, 0.35, fract(rockStratum(wp))));
            float m = (0.8 + 0.34 * strata) * (0.9 + 0.2 * grain) * (1.0 - 0.2 * crack) * mix(1.0, under, step(0.001, uRockBump));
            gl_FragColor.rgb *= mix(1.0, m, wall);
          }`,
        },
      }),
    [atmo, rim, radius, rockBump],
  );
  const exclude = useMemo(() => (x: number, z: number) => !shape.inside(x, z, 0.93), [shape]);
  const region = useMemo<[number, number, number, number]>(() => [position[0] - radius * 1.3, position[2] - radius * 1.3, position[0] + radius * 1.3, position[2] + radius * 1.3], [position, radius]);
  const focus = useMemo<[number, number]>(() => grassFocus ?? [position[0], position[2]], [grassFocus, position]);

  return (
    <group>
      <mesh geometry={geometry} material={material} castShadow={shadows} receiveShadow={shadows} />
      {extras && <mesh geometry={extras} material={material} castShadow={shadows} receiveShadow={shadows} />}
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
