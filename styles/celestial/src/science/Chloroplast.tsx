import React, { useMemo } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER, patchCelestialMaterial } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";

/**
 * Cut-away chloroplast (illustrative model, units = micrometres before `scale`).
 * Structure follows the textbook organelle: a lens-shaped body (~6 µm long) bounded by a double membrane
 * (outer + inner envelope); inside, the stroma holds stacks of disc-shaped thylakoids (grana, 8–14 discs)
 * whose membranes lie parallel to the long axis, joined by flat stroma lamellae; plus starch grains,
 * plastoglobuli and ribosomes. Proportions are simplified for readability (see the frame's caption).
 * The front half of the envelope is removed so the internal membranes read.
 */
export type ChloroplastProps = {
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: number;
  /** Semi-axes (µm) of the envelope: long, thin, wide. */
  axes?: [number, number, number];
  seed?: number;
  /** 0..1: membranes and grana assemble (for reveal animation). */
  reveal?: number;
};

export type ChloroplastLayout = {
  grana: { c: [number, number, number]; r: number; discs: number }[];
  starch: { c: [number, number, number]; s: [number, number, number] }[];
};

const DISC_H = 0.034;
const DISC_GAP = 0.02;

export const chloroplastLayout = (axes: [number, number, number] = [3, 1.15, 1.55], seed = 4): ChloroplastLayout => {
  const rnd = mulberry32(seed);
  const [a, b, c] = axes;
  const grana: ChloroplastLayout["grana"] = [];
  let tries = 0;
  while (grana.length < 22 && tries < 2000) {
    tries++;
    const x = (rnd() * 2 - 1) * a * 0.78;
    const z = -rnd() * c * 0.78; // back half (visible through the cut)
    const r = 0.24 + rnd() * 0.12;
    // inside the ellipse cross-section with margin
    if ((x / (a * 0.86)) ** 2 + (z / (c * 0.86)) ** 2 > 1 - r) continue;
    if (grana.some((g) => Math.hypot(g.c[0] - x, g.c[2] - z) < g.r + r + 0.16)) continue;
    const hMax = b * Math.sqrt(Math.max(0, 1 - (x / a) ** 2 - (z / c) ** 2)) * 0.8;
    const discs = Math.max(5, Math.min(14, Math.floor((hMax * 2) / (DISC_H + DISC_GAP)) - Math.floor(rnd() * 4)));
    const y = (rnd() - 0.5) * 0.2;
    grana.push({ c: [x, y, z], r, discs });
  }
  const starch: ChloroplastLayout["starch"] = [
    { c: [a * 0.42, -b * 0.18, -c * 0.5], s: [0.42, 0.26, 0.32] },
    { c: [-a * 0.5, b * 0.12, -c * 0.28], s: [0.34, 0.22, 0.28] },
  ];
  return { grana, starch };
};

const membraneFrag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uColor; uniform vec3 uInner; uniform float uAlpha;
varying vec3 vW; varying vec3 vN;
void main() {
  vec3 N = normalize(vN) * (gl_FrontFacing ? 1.0 : -1.0);
  vec3 V = normalize(cameraPosition - vW);
  float ndv = abs(dot(N, V));
  float fres = pow(1.0 - ndv, 2.0);
  // outside face: glassy fresnel glow; inside face (seen through the cut): soft green lining
  vec3 col = gl_FrontFacing ? uColor * (0.25 + 1.4 * fres) : uInner * (0.35 + 0.5 * ndv);
  float a = gl_FrontFacing ? uAlpha * (0.25 + 0.75 * fres) : uAlpha * 0.85;
  gl_FragColor = vec4(col * a, a);
}
`;
const membraneVert = /* glsl */ `
varying vec3 vW; varying vec3 vN;
void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }
`;

export const Chloroplast: React.FC<ChloroplastProps> = ({ position = [0, 0, 0], rotation = [0, 0, 0], scale = 1, axes = [3, 1.15, 1.55], seed = 4, reveal = 1 }) => {
  const { atmo } = useCelestial();
  const layout = useMemo(() => chloroplastLayout(axes, seed), [axes, seed]);
  const [a, b, c] = axes;

  const shells = useMemo(() => {
    // back half (z <= 0) of the envelope: phi ∈ [π, 2π]
    const outer = new THREE.SphereGeometry(1, 128, 64, Math.PI, Math.PI);
    outer.scale(a, b, c);
    const inner = new THREE.SphereGeometry(1, 128, 64, Math.PI, Math.PI);
    inner.scale(a - 0.06, b - 0.06, c - 0.06);
    // cut rim: elliptical band between the two membranes in the z = 0 plane
    const rimPts: number[] = [];
    const idx: number[] = [];
    const S = 160;
    for (let i = 0; i <= S; i++) {
      const t = (i / S) * Math.PI * 2;
      rimPts.push(Math.cos(t) * a, Math.sin(t) * b, 0, Math.cos(t) * (a - 0.06), Math.sin(t) * (b - 0.06), 0);
      if (i < S) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    }
    const rim = new THREE.BufferGeometry();
    rim.setAttribute("position", new THREE.Float32BufferAttribute(rimPts, 3));
    rim.setIndex(idx);
    rim.computeVertexNormals();
    return { outer, inner, rim };
  }, [a, b, c]);

  const thylakoids = useMemo(() => {
    const parts: THREE.BufferGeometry[] = [];
    const rnd = mulberry32(seed + 9);
    layout.grana.forEach((g) => {
      const total = g.discs * (DISC_H + DISC_GAP);
      for (let k = 0; k < g.discs; k++) {
        const disc = new THREE.CylinderGeometry(g.r * (0.96 + rnd() * 0.06), g.r * (0.96 + rnd() * 0.06), DISC_H, 40, 1);
        disc.translate(g.c[0] + (rnd() - 0.5) * 0.02, g.c[1] - total / 2 + k * (DISC_H + DISC_GAP), g.c[2] + (rnd() - 0.5) * 0.02);
        parts.push(disc.toNonIndexed());
      }
    });
    // stroma lamellae: flat thylakoid sheets linking neighbouring grana at disc levels
    layout.grana.forEach((g, i) => {
      const near = layout.grana
        .map((h, j) => ({ j, d: Math.hypot(h.c[0] - g.c[0], h.c[2] - g.c[2]) }))
        .filter((o) => o.j > i && o.d < 1.25)
        .slice(0, 2);
      near.forEach(({ j, d }) => {
        const h = layout.grana[j];
        for (let s = 0; s < 2; s++) {
          const y = g.c[1] + (rnd() - 0.5) * Math.min(g.discs, h.discs) * (DISC_H + DISC_GAP) * 0.7;
          const sheet = new THREE.BoxGeometry(d, 0.016, 0.1 + rnd() * 0.08);
          sheet.rotateY(-Math.atan2(h.c[2] - g.c[2], h.c[0] - g.c[0]));
          // gentle slant, as lamellae run helically around the grana
          sheet.rotateZ((rnd() - 0.5) * 0.25);
          sheet.translate((g.c[0] + h.c[0]) / 2, y, (g.c[2] + h.c[2]) / 2);
          parts.push(sheet.toNonIndexed());
        }
      });
    });
    const m = mergeGeometries(parts);
    m.deleteAttribute("uv");
    return m;
  }, [layout, seed]);

  const extras = useMemo(() => {
    const parts: THREE.BufferGeometry[] = [];
    layout.starch.forEach((s) => {
      const g = new THREE.SphereGeometry(1, 32, 16);
      g.scale(...s.s);
      g.translate(...s.c);
      parts.push(g);
    });
    return mergeGeometries(parts);
  }, [layout]);

  const globules = useMemo(() => {
    const rnd = mulberry32(seed + 33);
    const pts: { p: [number, number, number]; r: number }[] = [];
    while (pts.length < 9) {
      const p: [number, number, number] = [(rnd() * 2 - 1) * a * 0.75, (rnd() - 0.5) * b, -rnd() * c * 0.75];
      if ((p[0] / a) ** 2 + (p[1] / b) ** 2 + (p[2] / c) ** 2 < 0.6) pts.push({ p, r: 0.05 + rnd() * 0.04 });
    }
    return pts;
  }, [a, b, c, seed]);

  const ribosomes = useMemo(() => {
    const rnd = mulberry32(seed + 71);
    const g = new THREE.IcosahedronGeometry(0.011, 1);
    const mat = new THREE.MeshBasicMaterial({ color: new THREE.Color("#BFEFD0").multiplyScalar(0.9) });
    const N = 300;
    const im = new THREE.InstancedMesh(g, mat, N);
    const m = new THREE.Matrix4();
    let i = 0;
    while (i < N) {
      const p = [(rnd() * 2 - 1) * a, (rnd() * 2 - 1) * b, -rnd() * c];
      if ((p[0] / (a * 0.9)) ** 2 + (p[1] / (b * 0.9)) ** 2 + (p[2] / (c * 0.9)) ** 2 > 1) continue;
      m.makeTranslation(p[0], p[1], p[2]);
      im.setMatrixAt(i++, m);
    }
    return im;
  }, [a, b, c, seed]);

  const mats = useMemo(() => {
    const membrane = (color: string, inner: string, alpha: number) =>
      new THREE.ShaderMaterial({
        uniforms: { ...atmo, uColor: { value: new THREE.Color(color) }, uInner: { value: new THREE.Color(inner) }, uAlpha: { value: alpha } },
        vertexShader: membraneVert,
        fragmentShader: membraneFrag,
        transparent: true,
        premultipliedAlpha: true,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
    return {
      outer: membrane("#B8F2D2", "#1E5A44", 0.55),
      inner: membrane("#8CE0B0", "#16463A", 0.7),
      rim: patchCelestialMaterial(new THREE.MeshLambertMaterial({ color: "#A6E8C0", emissive: new THREE.Color("#3A8A62"), side: THREE.DoubleSide }), atmo, { rim: 0.6, key: "chl-rim" }),
      thylakoid: patchCelestialMaterial(new THREE.MeshLambertMaterial({ color: "#3FA864", emissive: new THREE.Color("#0E3A22") }), atmo, { rim: 1.4, key: "thylakoid" }),
      starch: patchCelestialMaterial(new THREE.MeshLambertMaterial({ color: "#F1E6C8", emissive: new THREE.Color("#2A2618") }), atmo, { rim: 0.8, key: "starch" }),
      globule: new THREE.MeshBasicMaterial({ color: new THREE.Color("#FFD27A").multiplyScalar(1.8) }),
    };
  }, [atmo]);

  const k = THREE.MathUtils.smoothstep(reveal, 0, 1);
  return (
    <group position={position} rotation={rotation} scale={scale}>
      <mesh geometry={shells.inner} material={mats.inner} renderOrder={2} />
      <mesh geometry={shells.outer} material={mats.outer} renderOrder={3} />
      <mesh geometry={shells.rim} material={mats.rim} />
      <group scale={[1, 0.2 + 0.8 * k, 1]}>
        <mesh geometry={thylakoids} material={mats.thylakoid} castShadow receiveShadow />
      </group>
      <mesh geometry={extras} material={mats.starch} />
      {globules.map((g, i) => (
        <mesh key={i} position={g.p} material={mats.globule}>
          <sphereGeometry args={[g.r, 16, 8]} />
        </mesh>
      ))}
      <primitive object={ribosomes} />
    </group>
  );
};
