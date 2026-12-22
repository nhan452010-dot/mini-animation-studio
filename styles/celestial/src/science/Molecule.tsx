import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";

/**
 * Scientifically placed ball-and-stick molecule (coordinates from RDKit, see data/molecules/*.json)
 * in the CELESTIAL "luminous glass" style: translucent atoms with a soft inner core, fresnel rim and
 * aerial depth haze; bonds are split half-and-half in the two element colours.
 * Element colours stay recognisable (CPK-derived: C dark, H ivory, O red, N blue) but are tuned to the palette.
 */
export type MoleculeData = {
  name: string;
  formula: string;
  atoms: { el: string; x: number; y: number; z: number }[];
  bonds: { a: number; b: number; order: number; aromatic: boolean }[];
};

export const ELEMENT_STYLE: Record<string, { color: string; core: string; radius: number }> = {
  // radius = 0.3 × van der Waals radius (Å): H 1.20, C 1.70, N 1.55, O 1.52, S 1.80, P 1.80
  H: { color: "#E9E4DA", core: "#FFF8EC", radius: 0.36 },
  C: { color: "#30323E", core: "#8C90A8", radius: 0.51 },
  N: { color: "#3F7BEA", core: "#BFD6FF", radius: 0.465 },
  O: { color: "#E0412F", core: "#FF9C7E", radius: 0.456 },
  S: { color: "#E8C454", core: "#FFF1B8", radius: 0.54 },
  P: { color: "#E9944A", core: "#FFE0B8", radius: 0.54 },
};

export type MoleculeProps = {
  data: MoleculeData;
  /** World units per Ångström. */
  scale?: number;
  position?: [number, number, number];
  rotation?: [number, number, number];
  /** 0..1 build-up: atoms pop in sequentially, bonds grow after both atoms exist. */
  reveal?: number;
  opacity?: number;
  coreGlow?: number;
  bondRadius?: number;
};

const vert = /* glsl */ `
varying vec3 vN; varying vec3 vW; varying vec3 vColor; varying vec3 vCore;
attribute vec3 aColor; attribute vec3 aCore;
void main() {
  vec4 wp = modelMatrix * instanceMatrix * vec4(position, 1.0);
  vN = normalize(mat3(modelMatrix * instanceMatrix) * normal);
  vW = wp.xyz; vColor = aColor; vCore = aCore;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform float uOpacity; uniform float uCoreGlow; uniform float uIsBond;
varying vec3 vN; varying vec3 vW; varying vec3 vColor; varying vec3 vCore;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  float ndv = clamp(dot(N, V), 0.0, 1.0);
  vec3 albedo = vColor;
  // soft key + sky/ground ambient (matches CELESTIAL light scaling)
  vec3 lit = celestialLight(albedo, N, 0.6, 1.0);
  // inner core: brightest where we look straight through the sphere (thickness ~ ndv)
  float core = pow(ndv, 3.0) * uCoreGlow * (1.0 - uIsBond * 0.7) * 0.6;
  vec3 col = lit + vCore * core;
  // glassy fresnel rim, tinted by the element colour and the world rim colour
  float fr = pow(1.0 - ndv, 2.5);
  col += mix(vCore, uRimColor, 0.4) * fr * (0.6 + uRimStrength);
  // spec glint from the key light
  vec3 H = normalize(uSunDir + V);
  col += uSunColor * pow(max(dot(N, H), 0.0), 60.0) * 0.6;
  float a = mix(uOpacity, 1.0, fr * 0.8);
  col = applyCelestialAtmosphere(col, vW);
  gl_FragColor = vec4(col, a);
}
`;

const smooth = (x: number) => x * x * (3 - 2 * x);

export const Molecule: React.FC<MoleculeProps> = ({
  data,
  scale = 1,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  reveal = 1,
  opacity = 0.82,
  coreGlow = 1.4,
  bondRadius = 0.12,
}) => {
  const { atmo } = useCelestial();
  const makeMat = (isBond: number) =>
    new THREE.ShaderMaterial({
      uniforms: { ...atmo, uOpacity: { value: opacity }, uCoreGlow: { value: coreGlow }, uIsBond: { value: isBond } },
      vertexShader: vert,
      fragmentShader: frag,
      transparent: true,
      depthWrite: true,
    });
  const atomMat = useMemo(() => makeMat(0), [atmo, opacity, coreGlow]); // eslint-disable-line react-hooks/exhaustive-deps
  const bondMat = useMemo(() => makeMat(1), [atmo, opacity, coreGlow]); // eslint-disable-line react-hooks/exhaustive-deps

  const atomMesh = useMemo(() => {
    const geo = new THREE.SphereGeometry(1, 40, 28);
    const n = data.atoms.length;
    const col = new Float32Array(n * 3);
    const core = new Float32Array(n * 3);
    const c = new THREE.Color();
    data.atoms.forEach((a, i) => {
      const st = ELEMENT_STYLE[a.el] ?? ELEMENT_STYLE.C;
      c.set(st.color);
      col.set([c.r, c.g, c.b], i * 3);
      c.set(st.core);
      core.set([c.r, c.g, c.b], i * 3);
    });
    geo.setAttribute("aColor", new THREE.InstancedBufferAttribute(col, 3));
    geo.setAttribute("aCore", new THREE.InstancedBufferAttribute(core, 3));
    const m = new THREE.InstancedMesh(geo, atomMat, n);
    m.frustumCulled = false;
    return m;
  }, [data, atomMat]);

  // Bonds: each bond -> 2 half-cylinders (per element colour); multiple bonds offset in the local plane.
  const bondSpec = useMemo(() => {
    const out: { from: THREE.Vector3; to: THREE.Vector3; el: string; atomA: number; atomB: number; r: number }[] = [];
    const P = data.atoms.map((a) => new THREE.Vector3(a.x, a.y, a.z));
    data.bonds.forEach((b) => {
      const pa = P[b.a];
      const pb = P[b.b];
      const dir = pb.clone().sub(pa).normalize();
      // plane reference: a neighbour of atom a (not b), else any perpendicular
      const nb = data.bonds.find((o) => (o.a === b.a && o.b !== b.b) || (o.b === b.a && o.a !== b.b));
      let perp: THREE.Vector3;
      if (nb) {
        const other = P[nb.a === b.a ? nb.b : nb.a];
        perp = other.clone().sub(pa).projectOnPlane(dir).normalize();
      } else perp = new THREE.Vector3(0, 1, 0).cross(dir).normalize();
      const order = b.aromatic ? 1.5 : b.order;
      const lines = order >= 2.5 ? [-1, 0, 1] : order >= 1.5 ? [-0.5, 0.5] : [0];
      const off = 0.19;
      const r = lines.length > 1 ? bondRadius * 0.72 : bondRadius;
      lines.forEach((k) => {
        const o = perp.clone().multiplyScalar(k * off);
        const a0 = pa.clone().add(o);
        const b0 = pb.clone().add(o);
        const mid = a0.clone().lerp(b0, 0.5);
        out.push({ from: a0, to: mid, el: data.atoms[b.a].el, atomA: b.a, atomB: b.b, r });
        out.push({ from: b0, to: mid, el: data.atoms[b.b].el, atomA: b.a, atomB: b.b, r });
      });
    });
    return out;
  }, [data, bondRadius]);

  const bondMesh = useMemo(() => {
    const geo = new THREE.CylinderGeometry(1, 1, 1, 20, 1, true);
    geo.translate(0, 0.5, 0);
    const n = bondSpec.length;
    const col = new Float32Array(n * 3);
    const core = new Float32Array(n * 3);
    const c = new THREE.Color();
    bondSpec.forEach((s, i) => {
      const st = ELEMENT_STYLE[s.el] ?? ELEMENT_STYLE.C;
      c.set(st.color).lerp(new THREE.Color("#ffffff"), 0.15);
      col.set([c.r, c.g, c.b], i * 3);
      c.set(st.core);
      core.set([c.r, c.g, c.b], i * 3);
    });
    geo.setAttribute("aColor", new THREE.InstancedBufferAttribute(col, 3));
    geo.setAttribute("aCore", new THREE.InstancedBufferAttribute(core, 3));
    const m = new THREE.InstancedMesh(geo, bondMat, n);
    m.frustumCulled = false;
    return m;
  }, [bondSpec, bondMat]);

  // Deterministic per-frame instance transforms (reveal animation).
  const nA = data.atoms.length;
  const atomT = (i: number) => {
    const start = (i / nA) * 0.7;
    return smooth(Math.min(1, Math.max(0, (reveal - start) / 0.18)));
  };
  const m4 = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  data.atoms.forEach((a, i) => {
    const st = ELEMENT_STYLE[a.el] ?? ELEMENT_STYLE.C;
    const k = atomT(i);
    const pop = k * (1 + 0.12 * Math.sin(k * Math.PI));
    m4.compose(new THREE.Vector3(a.x, a.y, a.z), q.identity(), new THREE.Vector3(1, 1, 1).multiplyScalar(st.radius * pop + 1e-4));
    atomMesh.setMatrixAt(i, m4);
  });
  atomMesh.instanceMatrix.needsUpdate = true;
  const up = new THREE.Vector3(0, 1, 0);
  bondSpec.forEach((s, i) => {
    // a bond grows once both atoms are mostly there, and thickens with length, so no stub sticks out of a small atom
    const g = THREE.MathUtils.smoothstep(Math.min(atomT(s.atomA), atomT(s.atomB)), 0.4, 1);
    const r = Math.max(s.r * Math.min(1, g * 1.8), 1e-4);
    const d = s.to.clone().sub(s.from);
    const len = d.length() * g;
    q.setFromUnitVectors(up, d.clone().normalize());
    m4.compose(s.from, q, new THREE.Vector3(r, Math.max(len, 1e-4), r));
    bondMesh.setMatrixAt(i, m4);
  });
  bondMesh.instanceMatrix.needsUpdate = true;

  return (
    <group position={position} rotation={rotation} scale={scale}>
      <primitive object={bondMesh} />
      <primitive object={atomMesh} />
    </group>
  );
};
