import React, { useMemo } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";

/**
 * Luminous crystals (CELESTIAL "luminousCrystal" family): faceted elongated prisms whose light comes from
 * inside: emissive core gradient toward the tip, fresnel edge glow, faint internal banding. Flat facets are
 * intentional here (crystal), the silhouettes are irregular clusters rather than single primitives.
 */
export type CrystalSpec = { position: [number, number, number]; height: number; radius: number; tilt?: [number, number]; seed?: number };

const vert = /* glsl */ `
attribute float aH;
varying vec3 vW; varying vec3 vN; varying float vH;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal); vH = aH;
  gl_Position = projectionMatrix * viewMatrix * w;
}
`;
const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uCore; uniform vec3 uEdge; uniform vec3 uDeep; uniform float uGlow;
varying vec3 vW; varying vec3 vN; varying float vH;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  float ndv = abs(dot(N, V));
  float fres = pow(1.0 - ndv, 2.2);
  float band = 0.5 + 0.5 * sin(vH * 18.0 + snoise(vW * 0.6) * 2.0);
  vec3 col = mix(uDeep, uCore, smoothstep(0.0, 1.0, vH)) * (0.55 + 0.25 * band);
  col += uEdge * fres * 1.6;
  col *= uGlow;
  col = applyCelestialAtmosphere(col, vW);
  gl_FragColor = vec4(col, 1.0);
}
`;

const prism = (h: number, r: number, sides: number, rnd: () => number) => {
  const g = new THREE.CylinderGeometry(r * (0.75 + rnd() * 0.2), r, h, sides, 1, false);
  g.translate(0, h / 2, 0);
  // pointed tip
  const tip = new THREE.ConeGeometry(r * (0.75 + rnd() * 0.2), h * (0.22 + rnd() * 0.12), sides);
  tip.translate(0, h + h * 0.13, 0);
  const merged = mergeGeometries([g.toNonIndexed(), tip.toNonIndexed()]);
  merged.computeVertexNormals();
  const pos = merged.attributes.position as THREE.BufferAttribute;
  const aH = new Float32Array(pos.count);
  for (let i = 0; i < pos.count; i++) aH[i] = Math.min(1, pos.getY(i) / (h * 1.3));
  merged.setAttribute("aH", new THREE.BufferAttribute(aH, 1));
  merged.deleteAttribute("uv");
  return merged;
};

export const Crystals: React.FC<{ crystals: CrystalSpec[]; core?: string; edge?: string; deep?: string; glow?: number }> = ({
  crystals,
  core = "#BFF4EE",
  edge = "#E8ECFF",
  deep = "#2A2E7A",
  glow = 1.4,
}) => {
  const { atmo } = useCelestial();
  const geometry = useMemo(() => {
    const parts: THREE.BufferGeometry[] = [];
    crystals.forEach((c, ci) => {
      const rnd = mulberry32(c.seed ?? 100 + ci);
      const n = 3 + Math.floor(rnd() * 3);
      for (let i = 0; i < n; i++) {
        const hh = c.height * (i === 0 ? 1 : 0.35 + rnd() * 0.45);
        const rr = c.radius * (i === 0 ? 1 : 0.4 + rnd() * 0.4);
        const g = prism(hh, rr, 6, rnd);
        const tx = i === 0 ? (c.tilt?.[0] ?? 0) : (rnd() - 0.5) * 0.9;
        const tz = i === 0 ? (c.tilt?.[1] ?? 0) : (rnd() - 0.5) * 0.9;
        g.rotateY(rnd() * Math.PI);
        g.rotateX(tx);
        g.rotateZ(tz);
        g.translate(c.position[0] + (i ? (rnd() - 0.5) * c.radius * 2 : 0), c.position[1], c.position[2] + (i ? (rnd() - 0.5) * c.radius * 2 : 0));
        parts.push(g);
      }
    });
    return mergeGeometries(parts);
  }, [crystals]);
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { ...atmo, uCore: { value: new THREE.Color(core) }, uEdge: { value: new THREE.Color(edge) }, uDeep: { value: new THREE.Color(deep) }, uGlow: { value: glow } },
        vertexShader: vert,
        fragmentShader: frag,
      }),
    [atmo, core, edge, deep, glow],
  );
  return <mesh geometry={geometry} material={material} />;
};
