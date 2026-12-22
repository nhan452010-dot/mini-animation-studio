import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER, CELESTIAL_VERTEX_HEADER } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";

/**
 * Back-lit leaf with pinnate, loop-forming (brochidodromous) venation and a reticulate areole network.
 * The blade transmits warm light when the sun is behind it; veins read paler. "Energy" sprites travel
 * from the blade along secondary veins into the midrib and down to the petiole: a symbolic depiction of
 * sugar export through the phloem (source → sink), not real transport speed.
 * Local frame: leaf axis +y (base at 0, tip at `length`), width along x, blade normal ≈ +z.
 */
export type LeafProps = {
  position?: [number, number, number];
  rotation?: [number, number, number];
  length?: number;
  width?: number;
  secondaries?: number;
  cup?: number;
  arch?: number;
  colors?: { blade: string; transmit: string; vein: string; edge: string };
  flow?: { count: number; speed: number; color: string; size: number };
  seed?: number;
};

export type LeafGeometryFns = {
  halfWidth: (t: number) => number;
  surface: (s: number, t: number) => THREE.Vector3;
  /** Midrib first, then secondaries. `taper` is the tip radius as a fraction of `radius`. */
  veins: { pts: THREE.Vector3[]; radius: number; taper: number }[];
};

export const makeLeaf = (length: number, width: number, secondaries: number, cup: number, arch: number, seed: number): LeafGeometryFns => {
  const rnd = mulberry32(seed);
  const halfWidth = (t: number) => {
    const tt = THREE.MathUtils.clamp(t, 0, 1);
    return (width / 2) * Math.pow(Math.sin(Math.PI * Math.pow(tt, 0.72)), 0.85) * (1 - 0.18 * tt);
  };
  const surface = (s: number, t: number) => {
    const w = halfWidth(t);
    const x = s * w;
    const y = t * length;
    const z = cup * (s * s) * w + arch * length * (t * t - t * 0.6) + 0.012 * length * Math.sin(t * 9 + s * 2);
    return new THREE.Vector3(x, y, z);
  };
  const veins: LeafGeometryFns["veins"] = [];
  const mid: THREE.Vector3[] = [];
  for (let i = 0; i <= 60; i++) {
    const t = -0.07 + (i / 60) * 1.05;
    mid.push(t < 0 ? new THREE.Vector3(0, t * length, surface(0, 0).z - 0.03 * length * t) : surface(0, Math.min(t, 0.985)).add(new THREE.Vector3(0, 0, 0.004 * length)));
  }
  veins.push({ pts: mid, radius: 0.0072 * length, taper: 0.3 });
  for (let side = -1; side <= 1; side += 2) {
    for (let k = 0; k < secondaries; k++) {
      const t0 = 0.08 + (k / secondaries) * 0.78 + (side > 0 ? 0.025 : 0) + (rnd() - 0.5) * 0.02;
      const bend = 0.17 + 0.06 * rnd(); // one value per vein: drawing it per point would kink the curve
      const pts: THREE.Vector3[] = [];
      for (let j = 0; j <= 32; j++) {
        const u = j / 32;
        const wob = 0.005 * Math.sin(u * 5 + k * 1.7 + side);
        // Start on the midrib. A gap at the root becomes visible on macro approaches.
        const s = side * 0.9 * Math.pow(u, 0.9);
        const t = t0 + bend * u * u + 0.06 * u + wob; // curves toward the tip
        if (Math.abs(s) > 0.92) break;
        pts.push(surface(s, Math.min(t, 0.97)).add(new THREE.Vector3(0, 0, 0.0055 * length)));
      }
      if (pts.length > 3) veins.push({ pts, radius: 0.003 * length * (1 - 0.4 * (k / secondaries)), taper: 0.22 });
    }
  }
  return { halfWidth, surface, veins };
};

const bladeVert = /* glsl */ `
${CELESTIAL_VERTEX_HEADER}
varying vec3 vW; varying vec3 vN; varying vec2 vST;
attribute vec2 aST;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal); vST = aST;
  gl_Position = projectionMatrix * viewMatrix * w;
}
`;
const bladeFrag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uBlade; uniform vec3 uTransmit; uniform vec3 uVein; uniform vec3 uEdge; uniform float uSecondaries;
varying vec3 vW; varying vec3 vN; varying vec2 vST;
vec2 hash2(vec2 p) { p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3))); return fract(sin(p) * 43758.5453); }
float cellEdge(vec2 p) {
  vec2 i = floor(p); vec2 f = fract(p);
  float d1 = 8.0; float d2 = 8.0;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 g = vec2(float(x), float(y));
    vec2 o = hash2(i + g);
    float d = length(g + o - f);
    if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) { d2 = d; }
  }
  return d2 - d1;
}
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  if (dot(N, V) < 0.0) N = -N;
  float s = vST.x; float t = vST.y;
  // reticulate areoles (tertiary/quaternary veins) between the secondaries
  float e1 = cellEdge(vec2(s * 9.0, t * 26.0));
  float e2 = cellEdge(vec2(s * 22.0 + 3.0, t * 60.0));
  float areole = (1.0 - smoothstep(0.0, 0.09, e1)) * 0.7 + (1.0 - smoothstep(0.0, 0.07, e2)) * 0.35;
  // light: front diffuse + transmitted light when the sun is behind the blade
  float ndl = dot(N, uSunDir);
  float front = max(ndl, 0.0);
  float back = max(-ndl, 0.0) * pow(max(dot(-V, uSunDir), 0.0), 1.5);
  vec3 tissue = mix(uBlade, uEdge, smoothstep(0.82, 1.0, abs(s)) * 0.7);
  vec3 col = tissue * (uAmbientSky * uAmbientIntensity * 0.35 + uSunColor * uSunIntensity * front * 0.32);
  vec3 trans = uTransmit * uSunColor * uSunIntensity * back * 0.4;
  trans = mix(trans, trans * 1.25 + uVein * back * 0.35, areole);
  col += trans;
  col += uVein * areole * 0.05;
  col = applyCelestialAtmosphere(col, vW);
  gl_FragColor = vec4(col, 1.0);
}
`;

const veinFrag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uVein; uniform vec3 uTransmit;
varying vec3 vW; varying vec3 vN;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  float back = pow(max(dot(-V, uSunDir), 0.0), 1.5);
  float ndl = max(dot(N, uSunDir), 0.0);
  vec3 col = uVein * (uAmbientSky * uAmbientIntensity * 0.4 + uSunColor * uSunIntensity * ndl * 0.3) + uTransmit * uSunColor * uSunIntensity * back * 0.75;
  col = applyCelestialAtmosphere(col, vW);
  gl_FragColor = vec4(col, 1.0);
}
`;
const simpleVert = /* glsl */ `
varying vec3 vW; varying vec3 vN;
void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }
`;

const flowVert = /* glsl */ `
attribute float aSize; attribute float aGlow;
uniform float uPixelScale;
varying float vGlow;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = aSize * uPixelScale / -mv.z;
  vGlow = aGlow;
}
`;
const flowFrag = /* glsl */ `
uniform vec3 uColor;
varying float vGlow;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  float a = (exp(-d * d * 9.0) + 0.3 * exp(-d * d * 2.2)) * smoothstep(1.0, 0.75, d) * vGlow;
  gl_FragColor = vec4(uColor * a * 3.0, a);
}
`;

export const Leaf: React.FC<LeafProps & { time: number }> = ({
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  length = 1,
  width = 0.46,
  secondaries = 9,
  cup = 0.18,
  arch = 0.08,
  colors = { blade: "#3E7A36", transmit: "#B7D84A", vein: "#F2F0B0", edge: "#8A9A3A" },
  flow = { count: 140, speed: 0.12, color: "#FFE7A0", size: 0.03 },
  seed = 3,
  time,
}) => {
  const { atmo } = useCelestial();
  const leaf = useMemo(() => makeLeaf(length, width, secondaries, cup, arch, seed), [length, width, secondaries, cup, arch, seed]);

  const blade = useMemo(() => {
    const NS = 64;
    const NT = 160;
    const pos: number[] = [];
    const st: number[] = [];
    const idx: number[] = [];
    for (let j = 0; j <= NT; j++) {
      const t = j / NT;
      for (let i = 0; i <= NS; i++) {
        const s = -1 + (2 * i) / NS;
        const p = leaf.surface(s, t);
        pos.push(p.x, p.y, p.z);
        st.push(s, t);
      }
    }
    for (let j = 0; j < NT; j++)
      for (let i = 0; i < NS; i++) {
        const a = j * (NS + 1) + i;
        idx.push(a, a + 1, a + NS + 1, a + 1, a + NS + 2, a + NS + 1);
      }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("aST", new THREE.Float32BufferAttribute(st, 2));
    g.setIndex(idx);
    g.computeVertexNormals();
    return g;
  }, [leaf]);

  const veinGeo = useMemo(() => {
    const RADIAL = 6;
    const geos = leaf.veins.map((v) => {
      const curve = new THREE.CatmullRomCurve3(v.pts);
      const rings = Math.max(12, v.pts.length * 2);
      const g = new THREE.TubeGeometry(curve, rings, v.radius, RADIAL, false);
      // veins thin toward their outer end: pull each ring in along its normals
      const p = g.attributes.position as THREE.BufferAttribute;
      const n = g.attributes.normal as THREE.BufferAttribute;
      for (let i = 0; i < p.count; i++) {
        const along = Math.floor(i / (RADIAL + 1)) / rings;
        const inset = v.radius * (1 - v.taper) * along;
        p.setXYZ(i, p.getX(i) - n.getX(i) * inset, p.getY(i) - n.getY(i) * inset, p.getZ(i) - n.getZ(i) * inset);
      }
      return g;
    });
    const merged = new THREE.BufferGeometry();
    // simple manual merge (TubeGeometry is indexed; keep positions/normals only)
    const pos: number[] = [];
    const nor: number[] = [];
    const idx: number[] = [];
    let off = 0;
    geos.forEach((g) => {
      const p = g.attributes.position.array as ArrayLike<number>;
      const n = g.attributes.normal.array as ArrayLike<number>;
      for (let i = 0; i < p.length; i++) {
        pos.push(p[i]);
        nor.push(n[i]);
      }
      const ix = g.index!.array as ArrayLike<number>;
      for (let i = 0; i < ix.length; i++) idx.push(ix[i] + off);
      off += p.length / 3;
    });
    merged.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    merged.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
    merged.setIndex(idx);
    return merged;
  }, [leaf]);

  // flow paths: each secondary vein from its outer end to the midrib, then down the midrib to the petiole
  const paths = useMemo(() => {
    const mid = leaf.veins[0].pts;
    return leaf.veins.slice(1).map((v) => {
      const start = v.pts[0];
      // nearest midrib index to this vein's junction
      let mi = 0;
      let best = 1e9;
      mid.forEach((p, i) => {
        const d = p.distanceTo(start);
        if (d < best) {
          best = d;
          mi = i;
        }
      });
      const pts = [...v.pts.slice().reverse(), ...mid.slice(0, mi + 1).reverse()];
      const cum = [0];
      for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + pts[i].distanceTo(pts[i - 1]));
      return { pts, cum, total: cum[cum.length - 1] };
    });
  }, [leaf]);

  const flowObj = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(flow.count * 3), 3));
    const size = new Float32Array(flow.count);
    const glow = new Float32Array(flow.count);
    g.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
    g.setAttribute("aGlow", new THREE.BufferAttribute(glow, 1));
    const m = new THREE.ShaderMaterial({
      uniforms: { uColor: { value: new THREE.Color(flow.color) }, uPixelScale: { value: 1 } },
      vertexShader: flowVert,
      fragmentShader: flowFrag,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const pts = new THREE.Points(g, m);
    pts.frustumCulled = false;
    // point size in world units → pixels, from the actual drawing buffer and camera fov (like <Motes/>)
    pts.onBeforeRender = (renderer, _scene, camera) => {
      const h = renderer.getDrawingBufferSize(new THREE.Vector2()).y;
      m.uniforms.uPixelScale.value = h / (2 * Math.tan(THREE.MathUtils.degToRad((camera as THREE.PerspectiveCamera).fov) / 2));
    };
    pts.renderOrder = 6;
    return pts;
  }, [flow.count, flow.color]);
  {
    const rnd = mulberry32(seed + 501);
    const pos = flowObj.geometry.attributes.position as THREE.BufferAttribute;
    const size = flowObj.geometry.attributes.aSize as THREE.BufferAttribute;
    const glow = flowObj.geometry.attributes.aGlow as THREE.BufferAttribute;
    const v = new THREE.Vector3();
    for (let i = 0; i < flow.count; i++) {
      const path = paths[i % paths.length];
      const phase = rnd();
      const sp = flow.speed * (0.8 + rnd() * 0.4);
      const u = (time * sp * (length / path.total) * 3 + phase) % 1;
      const d = u * path.total;
      let k = 1;
      while (k < path.cum.length - 1 && path.cum[k] < d) k++;
      const f = (d - path.cum[k - 1]) / Math.max(1e-6, path.cum[k] - path.cum[k - 1]);
      v.copy(path.pts[k - 1]).lerp(path.pts[k], f);
      pos.setXYZ(i, v.x, v.y, v.z + 0.006 * length);
      size.setX(i, flow.size * length * (0.7 + rnd() * 0.6));
      glow.setX(i, Math.sin(Math.PI * u) ** 0.5);
    }
    pos.needsUpdate = true;
    size.needsUpdate = true;
    glow.needsUpdate = true;
  }

  const mats = useMemo(
    () => ({
      blade: new THREE.ShaderMaterial({
        uniforms: {
          ...atmo,
          uBlade: { value: new THREE.Color(colors.blade) },
          uTransmit: { value: new THREE.Color(colors.transmit) },
          uVein: { value: new THREE.Color(colors.vein) },
          uEdge: { value: new THREE.Color(colors.edge) },
          uSecondaries: { value: secondaries },
        },
        vertexShader: bladeVert,
        fragmentShader: bladeFrag,
        side: THREE.DoubleSide,
        // push the blade back in depth so the vein tubes never z-fight / stair-step through it
        polygonOffset: true,
        polygonOffsetFactor: 2,
        polygonOffsetUnits: 2,
      }),
      vein: new THREE.ShaderMaterial({
        uniforms: { ...atmo, uVein: { value: new THREE.Color(colors.vein) }, uTransmit: { value: new THREE.Color(colors.vein) } },
        vertexShader: simpleVert,
        fragmentShader: veinFrag,
      }),
    }),
    [atmo, colors, secondaries],
  );

  return (
    <group position={position} rotation={rotation}>
      <mesh geometry={blade} material={mats.blade} />
      <mesh geometry={veinGeo} material={mats.vein} />
      <primitive object={flowObj} />
    </group>
  );
};
