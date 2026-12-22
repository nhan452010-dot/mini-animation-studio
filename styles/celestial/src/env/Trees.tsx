import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER, CELESTIAL_VERTEX_HEADER, MaterialHooks, patchCelestialMaterial } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";
import { createNoise } from "../lib/noise";
import { useDispose, useStable } from "../lib/useStable";

/**
 * Stylised painterly trees: organic tapered trunks with flared roots and branches (merged Lambert mesh),
 * plus canopies built from instanced alpha-tested leaf cards whose normals are bent outward from each
 * clump centre. That gives soft, volumetric "painted" foliage shading while the leaf cards break up the
 * silhouette (avoids the smooth-ball / broccoli look of plain displaced spheres).
 */
export type TreeSpec = {
  position: [number, number, number];
  height: number;
  trunkRadius?: number;
  canopyRadius?: number;
  clumps?: number;
  lean?: number;
  seed?: number;
};

export type ForestTreesProps = {
  trees: TreeSpec[];
  barkColors?: [string, string, string]; // dark, light, moss
  leafColors?: [string, string, string]; // inner/shadow, mid, sunlit tip
  translucencyColor?: string;
  cardsPerClump?: number;
  cardSize?: [number, number];
  wind?: number;
  rim?: number;
};

type Clump = { c: THREE.Vector3; r: number };

const leafVert = /* glsl */ `
${CELESTIAL_VERTEX_HEADER}
attribute vec4 aClump;   // xyz clump centre, w clump radius
attribute vec4 aLeaf;    // x hue jitter, y phase, z size, w height-in-canopy (0..1)
uniform float uWind;
varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying float vAO; varying float vHue; varying float vH;
void main() {
  vec3 p = position * aLeaf.z;
  vec4 wp = instanceMatrix * vec4(p, 1.0);
  wp = modelMatrix * wp;
  // gentle deterministic sway, stronger at the canopy rim
  float rr = length(wp.xyz - aClump.xyz) / max(aClump.w, 0.001);
  float sway = sin(uTime * 1.3 + aLeaf.y * 6.283 + wp.x * 0.15) * 0.06 + snoise(vec3(wp.xz * 0.05, uTime * 0.25)) * 0.08;
  wp.xyz += vec3(1.0, 0.15, 0.6) * sway * uWind * rr;
  vec3 cardN = normalize(mat3(modelMatrix * instanceMatrix) * vec3(0.0, 0.0, 1.0));
  vec3 sphereN = normalize(wp.xyz - aClump.xyz + vec3(0.0, aClump.w * 0.25, 0.0));
  vN = normalize(mix(cardN, sphereN, 0.82));
  vW = wp.xyz;
  vUv = uv;
  vAO = clamp(rr, 0.0, 1.2);
  vHue = aLeaf.x;
  vH = aLeaf.w;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const leafFrag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uLeafA; uniform vec3 uLeafB; uniform vec3 uLeafC; uniform vec3 uTrans;
varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying float vAO; varying float vHue; varying float vH;
// One pointed leaf attached at base, pointing along angle ang; returns shade (>0) inside, 0 outside.
float leafAt(vec2 q, vec2 base, float ang, float len, float wid) {
  vec2 d = q - base;
  float c = cos(ang), s = sin(ang);
  vec2 l = vec2(c * d.x + s * d.y, -s * d.x + c * d.y); // l.y along the leaf, l.x across
  float t = l.y / len;
  if (t < 0.0 || t > 1.0) return 0.0;
  float w = wid * pow(sin(3.14159 * t), 0.75) * (1.0 - 0.35 * t);
  if (abs(l.x) > w) return 0.0;
  // midrib and a soft cross-leaf gradient give each leaf its own facet of light
  float rib = smoothstep(0.0, 0.025, abs(l.x));
  return (0.82 + 0.18 * (l.x / max(w, 1e-3))) * mix(0.8, 1.0, rib);
}

void main() {
  // leaf cluster: a short twig with alternating leaves and a terminal leaf (not a single card-shaped leaf)
  vec2 q = vUv * 2.0 - 1.0;
  float flip = vHue > 0.0 ? 1.0 : -1.0;
  float shade = 0.0;
  for (int i = 0; i < 5; i++) {
    float fi = float(i);
    float side = mod(fi, 2.0) < 0.5 ? 1.0 : -1.0;
    vec2 base = vec2(0.0, -0.92 + fi * 0.27);
    float ang = side * flip * (0.85 - fi * 0.08);
    float sh = leafAt(q, base, ang, 0.7 - fi * 0.04, 0.27) * (0.9 + 0.1 * side);
    shade = max(shade, sh);
  }
  shade = max(shade, leafAt(q, vec2(0.0, 0.28), 0.0, 0.7, 0.27));
  if (shade <= 0.0) discard;
  vec3 N = normalize(vN) * (gl_FrontFacing ? 1.0 : 1.0);
  float hz = clamp(vH * 0.7 + vAO * 0.5 + vHue * 0.25, 0.0, 1.0);
  vec3 albedo = mix(uLeafA, uLeafB, smoothstep(0.1, 0.6, hz));
  albedo = mix(albedo, uLeafC, smoothstep(0.62, 1.0, hz) * 0.75);
  albedo *= shade;
  float ao = mix(0.35, 1.0, smoothstep(0.25, 1.0, vAO));
  vec3 col = celestialLight(albedo, N, 0.5, 1.0) * ao;
  // back-lit translucency (sunlight through leaves)
  vec3 V = normalize(cameraPosition - vW);
  float back = pow(clamp(dot(-V, uSunDir), 0.0, 1.0), 4.0);
  col += uTrans * uSunColor * uSunIntensity * 0.3183 * back * 0.35 * smoothstep(0.5, 1.1, vAO);
  col += celestialRim(N, vW) * 0.6;
  col = applyCelestialAtmosphere(col, vW);
  gl_FragColor = vec4(col, 1.0);
}
`;

const tube = (path: THREE.Vector3[], radii: number[], radial: number, n: ReturnType<typeof createNoise>, rootFlare: number) => {
  const pos: number[] = [];
  const nor: number[] = [];
  const t = new THREE.Vector3();
  const nrm = new THREE.Vector3();
  const bi = new THREE.Vector3();
  const up = new THREE.Vector3(0, 1, 0);
  for (let i = 0; i < path.length; i++) {
    const p = path[i];
    t.copy(path[Math.min(path.length - 1, i + 1)]).sub(path[Math.max(0, i - 1)]).normalize();
    nrm.copy(Math.abs(t.y) > 0.95 ? new THREE.Vector3(1, 0, 0) : up).cross(t).normalize();
    bi.copy(t).cross(nrm).normalize();
    const f = i / (path.length - 1);
    for (let j = 0; j <= radial; j++) {
      const a = (j / radial) * Math.PI * 2;
      let r = radii[i];
      // root flare lobes + bark ridges
      r *= 1 + rootFlare * Math.pow(Math.max(0, 1 - f * 6), 2) * (0.6 + 0.4 * Math.sin(a * 5 + p.x));
      r *= 1 + 0.06 * n.noise2(a * 3, p.y * 0.8) + 0.03 * Math.sin(a * 18 + p.y * 2.0);
      const dx = Math.cos(a) * r;
      const dz = Math.sin(a) * r;
      pos.push(p.x + nrm.x * dx + bi.x * dz, p.y + nrm.y * dx + bi.y * dz, p.z + nrm.z * dx + bi.z * dz);
      nor.push(nrm.x * Math.cos(a) + bi.x * Math.sin(a), nrm.y * Math.cos(a) + bi.y * Math.sin(a), nrm.z * Math.cos(a) + bi.z * Math.sin(a));
    }
  }
  const idx: number[] = [];
  for (let i = 0; i < path.length - 1; i++)
    for (let j = 0; j < radial; j++) {
      const a = i * (radial + 1) + j;
      const b = a + radial + 1;
      idx.push(a, b, a + 1, a + 1, b, b + 1);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setIndex(idx);
  return g;
};

/** Furrowed bark: long vertical plates broken by short cross-cracks, as bump and as occlusion in the furrows. */
const BARK_HOOKS: MaterialHooks = {
  fragmentHead: /* glsl */ `
  float barkHeight(vec3 p) {
    vec3 q = vec3(p.x * 3.4, p.y * 0.55, p.z * 3.4);
    q.xz += 0.35 * snoise(p * vec3(0.9, 0.7, 0.9));
    float plate = 1.0 - abs(snoise(q));
    float cross = 1.0 - abs(snoise(vec3(p.x * 2.2, p.y * 2.4, p.z * 2.2) + 7.3));
    return 1.0 - max(pow(plate, 3.0), pow(cross, 9.0) * 0.55);
  }`,
  fragmentNormal: /* glsl */ `
  {
    float e = 0.012;
    vec3 bp = vCWorldPos;
    float h0 = barkHeight(bp);
    vec3 g = vec3(barkHeight(bp + vec3(e, 0.0, 0.0)) - h0, barkHeight(bp + vec3(0.0, e, 0.0)) - h0, barkHeight(bp + vec3(0.0, 0.0, e)) - h0) / e;
    vec3 wn = normalize(vCWorldNormal);
    g -= wn * dot(g, wn);
    normal = normalize(normal - (viewMatrix * vec4(g, 0.0)).xyz * 0.09);
  }`,
  fragmentFinal: /* glsl */ `gl_FragColor.rgb *= mix(0.3, 1.15, smoothstep(0.0, 0.8, barkHeight(vCWorldPos)));`,
};

export const ForestTrees: React.FC<ForestTreesProps> = ({
  trees,
  barkColors: barkColorsProp = ["#3B2F36", "#6E5A55", "#5D7A45"],
  leafColors: leafColorsProp = ["#1E4A3A", "#4E8A4E", "#B9D477"],
  translucencyColor = "#D9F28A",
  cardsPerClump = 380,
  cardSize: cardSizeProp = [0.75, 1.35],
  wind = 1,
  rim = 0.5,
}) => {
  const barkColors = useStable(barkColorsProp);
  const leafColors = useStable(leafColorsProp);
  const cardSize = useStable(cardSizeProp);
  const { atmo } = useCelestial();

  const { trunkGeo, clumps } = useMemo(() => {
    const geos: THREE.BufferGeometry[] = [];
    const allClumps: Clump[] = [];
    trees.forEach((tr, ti) => {
      const seed = tr.seed ?? 100 + ti;
      const rnd = mulberry32(seed);
      const n = createNoise(seed);
      const H = tr.height;
      const R = tr.trunkRadius ?? H * 0.028;
      const CR = tr.canopyRadius ?? H * 0.28;
      const [x0, y0, z0] = tr.position;
      const lean = tr.lean ?? 0.06;
      const la = rnd() * Math.PI * 2;
      // trunk path: gentle S-curve
      const path: THREE.Vector3[] = [];
      const radii: number[] = [];
      const SEG = 22;
      const trunkTop = H * 0.72;
      for (let i = 0; i <= SEG; i++) {
        const f = i / SEG;
        const y = y0 - 0.3 + f * (trunkTop + 0.3);
        const bend = Math.sin(f * Math.PI * 1.2 + seed) * H * 0.02 + f * f * H * lean;
        path.push(new THREE.Vector3(x0 + Math.cos(la) * bend + n.noise2(f * 2, seed) * H * 0.012, y, z0 + Math.sin(la) * bend + n.noise2(seed, f * 2) * H * 0.012));
        radii.push(R * (1 - f * 0.62));
      }
      const trunk = tube(path, radii, 14, n, 1.1);
      const col = new Float32Array(trunk.attributes.position.count * 3);
      const dark = new THREE.Color(barkColors[0]);
      const light = new THREE.Color(barkColors[1]);
      const moss = new THREE.Color(barkColors[2]);
      const c = new THREE.Color();
      for (let i = 0; i < trunk.attributes.position.count; i++) {
        const px = trunk.attributes.position.getX(i);
        const py = trunk.attributes.position.getY(i);
        const pz = trunk.attributes.position.getZ(i);
        const ny = trunk.attributes.normal.getZ(i);
        const streak = n.noise2(Math.atan2(pz - z0, px - x0) * 4, py * 0.6) * 0.5 + 0.5;
        c.copy(dark).lerp(light, streak * 0.55);
        const mossAmt = (1 - THREE.MathUtils.smoothstep(py - y0, 0, H * 0.35)) * THREE.MathUtils.smoothstep(ny + n.noise2(px, pz) * 0.6, -0.2, 0.6);
        c.lerp(moss, mossAmt * 0.85);
        col.set([c.r, c.g, c.b], i * 3);
      }
      trunk.setAttribute("color", new THREE.BufferAttribute(col, 3));
      geos.push(trunk);
      // canopy clumps around the crown + branches to them
      const top = path[path.length - 1];
      const nClumps = tr.clumps ?? 6;
      for (let k = 0; k < nClumps; k++) {
        const a = (k / nClumps) * Math.PI * 2 + rnd() * 0.8;
        const out = k === 0 ? 0 : CR * (0.55 + rnd() * 0.45);
        const cy = top.y + (k === 0 ? CR * 0.55 : (rnd() - 0.35) * CR * 0.8);
        const cc = new THREE.Vector3(top.x + Math.cos(a) * out, cy, top.z + Math.sin(a) * out);
        const r = CR * (k === 0 ? 0.75 : 0.5 + rnd() * 0.25);
        allClumps.push({ c: cc, r });
        if (k > 0) {
          const start = path[Math.floor(SEG * (0.7 + rnd() * 0.25))];
          const bp: THREE.Vector3[] = [];
          const br: number[] = [];
          for (let i = 0; i <= 8; i++) {
            const f = i / 8;
            const pnt = start.clone().lerp(cc, f);
            pnt.y += Math.sin(f * Math.PI) * CR * 0.12;
            bp.push(pnt);
            br.push(R * 0.42 * (1 - f * 0.75));
          }
          const b = tube(bp, br, 8, n, 0);
          const bc = new Float32Array(b.attributes.position.count * 3);
          for (let i = 0; i < b.attributes.position.count; i++) bc.set([dark.r, dark.g, dark.b], i * 3);
          b.setAttribute("color", new THREE.BufferAttribute(bc, 3));
          geos.push(b);
        }
      }
    });
    // merge
    let total = 0;
    let totalIdx = 0;
    geos.forEach((g) => {
      total += g.attributes.position.count;
      totalIdx += g.index!.count;
    });
    const P = new Float32Array(total * 3);
    const N = new Float32Array(total * 3);
    const C = new Float32Array(total * 3);
    const I = new Uint32Array(totalIdx);
    let o = 0;
    let oi = 0;
    geos.forEach((g) => {
      P.set(g.attributes.position.array as Float32Array, o * 3);
      N.set(g.attributes.normal.array as Float32Array, o * 3);
      C.set(g.attributes.color.array as Float32Array, o * 3);
      const gi = g.index!.array;
      for (let i = 0; i < gi.length; i++) I[oi + i] = gi[i] + o;
      o += g.attributes.position.count;
      oi += gi.length;
      g.dispose();
    });
    const trunkGeo = new THREE.BufferGeometry();
    trunkGeo.setAttribute("position", new THREE.BufferAttribute(P, 3));
    trunkGeo.setAttribute("normal", new THREE.BufferAttribute(N, 3));
    trunkGeo.setAttribute("color", new THREE.BufferAttribute(C, 3));
    trunkGeo.setIndex(new THREE.BufferAttribute(I, 1));
    return { trunkGeo, clumps: allClumps };
  }, [trees, barkColors]);

  const trunkMat = useMemo(
    () => patchCelestialMaterial(new THREE.MeshLambertMaterial({ vertexColors: true }), atmo, { rim, key: "bark", hooks: BARK_HOOKS }),
    [atmo, rim],
  );

  const leaves = useMemo(() => {
    const geo = new THREE.PlaneGeometry(1, 1.6, 1, 1);
    const count = clumps.length * cardsPerClump;
    const clumpAttr = new Float32Array(count * 4);
    const leafAttr = new Float32Array(count * 4);
    const rnd = mulberry32(991);
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const e = new THREE.Euler();
    const mat = new THREE.ShaderMaterial({
      uniforms: {
        ...atmo,
        uWind: { value: wind },
        uLeafA: { value: new THREE.Color(leafColors[0]) },
        uLeafB: { value: new THREE.Color(leafColors[1]) },
        uLeafC: { value: new THREE.Color(leafColors[2]) },
        uTrans: { value: new THREE.Color(translucencyColor) },
      },
      vertexShader: leafVert,
      fragmentShader: leafFrag,
      side: THREE.DoubleSide,
    });
    const im = new THREE.InstancedMesh(geo, mat, count);
    let k = 0;
    clumps.forEach((cl) => {
      for (let i = 0; i < cardsPerClump; i++) {
        // surface-biased sampling inside an ellipsoid (flatter bottom)
        const u = rnd() * 2 - 1;
        const a = rnd() * Math.PI * 2;
        const s = Math.sqrt(1 - u * u);
        const rr = cl.r * Math.pow(rnd(), 0.25);
        const dir = new THREE.Vector3(s * Math.cos(a), u * (u < 0 ? 0.6 : 0.9), s * Math.sin(a));
        const p = cl.c.clone().addScaledVector(dir, rr);
        e.set(rnd() * Math.PI * 2, rnd() * Math.PI * 2, rnd() * Math.PI * 2);
        q.setFromEuler(e);
        m.compose(p, q, new THREE.Vector3(1, 1, 1));
        im.setMatrixAt(k, m);
        clumpAttr.set([cl.c.x, cl.c.y, cl.c.z, cl.r], k * 4);
        const hIn = THREE.MathUtils.clamp((p.y - (cl.c.y - cl.r)) / (2 * cl.r), 0, 1);
        leafAttr.set([rnd() - 0.5, rnd(), cardSize[0] + (cardSize[1] - cardSize[0]) * rnd(), hIn], k * 4);
        k++;
      }
    });
    geo.setAttribute("aClump", new THREE.InstancedBufferAttribute(clumpAttr, 4));
    geo.setAttribute("aLeaf", new THREE.InstancedBufferAttribute(leafAttr, 4));
    im.instanceMatrix.needsUpdate = true;
    im.frustumCulled = false;
    return im;
  }, [clumps, cardsPerClump, cardSize, atmo, wind, leafColors, translucencyColor]);
  useDispose(leaves, leaves.geometry, leaves.material);

  return (
    <group>
      <mesh geometry={trunkGeo} material={trunkMat} castShadow receiveShadow />
      <primitive object={leaves} />
    </group>
  );
};

/**
 * Soft volumetric light shafts: additive, camera-facing (around their own axis) ribbons aligned with the
 * sun direction, with length/edge falloff and slow noise breathing. Cheap stand-in for raymarched god rays.
 */
export type LightShaftsProps = {
  shafts: { origin: [number, number, number]; width: number; length: number; intensity?: number }[];
  color?: string;
  intensity?: number;
  /** Ground height: shafts fade out over the last 3 m above it (no hard intersection line). */
  floorY?: number;
};

const shaftVert = /* glsl */ `
uniform vec3 uDir; uniform float uWidth; uniform float uLen;
varying vec2 vUv; varying vec3 vW;
void main() {
  vec3 origin = (modelMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
  vec3 axis = normalize(uDir);
  vec3 toCam = normalize(cameraPosition - origin);
  vec3 side = normalize(cross(axis, toCam));
  vec3 p = origin + axis * (uv.y * uLen) + side * ((uv.x - 0.5) * uWidth * (1.0 + uv.y * 0.6));
  vUv = uv; vW = p;
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
}
`;
const shaftFrag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uColor; uniform float uI; uniform float uFloor;
varying vec2 vUv; varying vec3 vW;
void main() {
  float edge = smoothstep(0.0, 0.5, vUv.x) * smoothstep(1.0, 0.5, vUv.x);
  edge = pow(edge, 1.6);
  float along = smoothstep(0.0, 0.12, vUv.y) * (1.0 - smoothstep(0.35, 1.0, vUv.y));
  float breath = 0.75 + 0.25 * snoise(vec3(vUv.x * 3.0, vUv.y * 2.0 - uTime * 0.08, uTime * 0.1));
  float floorFade = smoothstep(uFloor, uFloor + 3.0, vW.y);
  float a = edge * along * breath * uI * floorFade;
  gl_FragColor = vec4(uColor * a, 1.0);
}
`;

export const LightShafts: React.FC<LightShaftsProps> = ({ shafts, color = "#FFF0C0", intensity = 0.35, floorY = -1e6 }) => {
  const { atmo, sunDir } = useCelestial();
  const geo = useMemo(() => new THREE.PlaneGeometry(1, 1, 1, 8), []);
  const mats = useMemo(
    () =>
      shafts.map(
        (s) =>
          new THREE.ShaderMaterial({
            uniforms: {
              ...atmo,
              uDir: { value: new THREE.Vector3() },
              uWidth: { value: s.width },
              uLen: { value: s.length },
              uColor: { value: new THREE.Color(color) },
              uI: { value: (s.intensity ?? 1) * intensity },
              uFloor: { value: floorY },
            },
            vertexShader: shaftVert,
            fragmentShader: shaftFrag,
            transparent: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
            side: THREE.DoubleSide,
          }),
      ),
    [shafts, color, intensity, atmo, floorY],
  );
  // shafts travel *away* from the sun (downward through the canopy)
  mats.forEach((m) => m.uniforms.uDir.value.copy(sunDir).multiplyScalar(-1));
  return (
    <group>
      {shafts.map((s, i) => (
        <mesh key={i} geometry={geo} material={mats[i]} position={s.origin} frustumCulled={false} renderOrder={5} />
      ))}
    </group>
  );
};
