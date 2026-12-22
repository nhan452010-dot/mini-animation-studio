import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER, CELESTIAL_VERTEX_HEADER } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";
import type { HeightFn } from "./Terrain";
import { useDispose, useStable } from "../lib/useStable";

/**
 * Forest-floor ferns: rosettes of arching fronds. Each frond is one curved strip; its leaflets are cut in the
 * fragment shader, so a plant costs a few hundred triangles however fine it looks. Fronds sway from the tip
 * and glow when lit from behind.
 */
export type FernSpec = { position: [number, number, number]; size: number; seed: number };

export type FernsProps = {
  plants: FernSpec[];
  frondsPerPlant?: number;
  /** [shaded base, body, sunlit tip] */
  colors?: [string, string, string];
  translucencyColor?: string;
  wind?: number;
};

const SEGMENTS = 14;

const vert = /* glsl */ `
${CELESTIAL_VERTEX_HEADER}
attribute vec4 aFrond; // x: phase, y: arch, z: hue jitter, w: length
uniform float uWind;
varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying float vHue;
void main() {
  float t = uv.y;
  float len = aFrond.w;
  // the rachis rises, then bows over under its own weight
  float reach = len * (t * 0.62 + 0.38 * t * t);
  float rise = len * (1.3 * t - (0.5 + 0.55 * aFrond.y) * t * t);
  float sway = (sin(uTime * 1.1 + aFrond.x * 6.283) * 0.03 + snoise(vec3(aFrond.x * 40.0, uTime * 0.3, 0.0)) * 0.05) * uWind * t * t * len;
  float halfW = len * 0.23 * pow(sin(3.14159 * clamp(t * 0.93 + 0.05, 0.0, 1.0)), 0.8) * (1.15 - 0.5 * t);
  // leaflets droop to either side of the rachis
  float droop = abs(position.x) * abs(position.x) * halfW * 0.7;
  vec3 p = vec3(position.x * 2.0 * halfW + sway, rise - droop, reach);
  vec3 tangent = normalize(vec3(0.0, 1.3 - 2.0 * (0.5 + 0.55 * aFrond.y) * t, 0.62 + 0.76 * t));
  vec3 n = normalize(cross(tangent, vec3(1.0, 0.0, 0.0)) + vec3(position.x * 0.9, 0.0, 0.0));
  if (n.y < 0.0) n = -n;
  vec4 wp = modelMatrix * instanceMatrix * vec4(p, 1.0);
  vN = normalize(mat3(modelMatrix * instanceMatrix) * n);
  vW = wp.xyz; vUv = uv; vHue = aFrond.z;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uA; uniform vec3 uB; uniform vec3 uC; uniform vec3 uTrans;
varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying float vHue;
void main() {
  float x = abs(vUv.x * 2.0 - 1.0);
  // leaflets: pairs swept toward the tip, each narrowing to a point
  float k = vUv.y * 17.0 - x * 1.7;
  float cell = abs(fract(k) - 0.5) * 2.0;
  float leaf = 1.0 - smoothstep(0.0, 0.06, cell - (0.92 - 0.75 * x * x));
  float stem = 1.0 - smoothstep(0.03, 0.06, x);
  if (max(leaf, stem) < 0.5 || vUv.y < 0.02) discard;
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  vec3 albedo = mix(uA, uB, smoothstep(0.0, 0.55, vUv.y + vHue * 0.2));
  albedo = mix(albedo, uC, smoothstep(0.45, 1.0, vUv.y + x * 0.2) * 0.7);
  albedo *= mix(1.0, 0.72, smoothstep(0.55, 0.95, cell)) * mix(1.0, 1.2, stem);
  float ao = mix(0.3, 1.0, smoothstep(0.0, 0.5, vUv.y));
  vec3 col = celestialLight(albedo, N, 0.5, 1.0) * ao;
  float back = pow(clamp(dot(-V, uSunDir) * 0.5 + 0.5, 0.0, 1.0), 3.0);
  col += uTrans * uSunColor * uSunIntensity * 0.3183 * back * 0.3 * ao * celestialCloudShadow(vW);
  col += celestialRim(N, vW) * 0.35;
  gl_FragColor = vec4(applyCelestialAtmosphere(col, vW), 1.0);
}
`;

export const Ferns: React.FC<FernsProps> = ({
  plants,
  frondsPerPlant = 13,
  colors: colorsProp = ["#12261E", "#2F5A37", "#86A95A"],
  translucencyColor = "#CFE98A",
  wind = 1,
}) => {
  const colors = useStable(colorsProp);
  const { atmo } = useCelestial();
  const mesh = useMemo(() => {
    const geo = new THREE.PlaneGeometry(1, 1, 4, SEGMENTS);
    const count = plants.length * frondsPerPlant;
    const attr = new Float32Array(count * 4);
    const mat = new THREE.ShaderMaterial({
      uniforms: {
        ...atmo,
        uWind: { value: wind },
        uA: { value: new THREE.Color(colors[0]) },
        uB: { value: new THREE.Color(colors[1]) },
        uC: { value: new THREE.Color(colors[2]) },
        uTrans: { value: new THREE.Color(translucencyColor) },
      },
      vertexShader: vert,
      fragmentShader: frag,
      side: THREE.DoubleSide,
    });
    const im = new THREE.InstancedMesh(geo, mat, count);
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const up = new THREE.Vector3(0, 1, 0);
    let k = 0;
    for (const plant of plants) {
      const rnd = mulberry32(plant.seed * 613 + 7);
      for (let i = 0; i < frondsPerPlant; i++) {
        // outer fronds arch low, inner ones stand up
        const ring = i / frondsPerPlant;
        q.setFromAxisAngle(up, i * 2.39996 + rnd() * 0.5);
        m.compose(new THREE.Vector3(...plant.position), q, new THREE.Vector3(1, 1, 1));
        im.setMatrixAt(k, m);
        attr.set([rnd(), 0.95 - 0.75 * ring + rnd() * 0.15, rnd() - 0.5, plant.size * (0.75 + 0.35 * rnd()) * (1 - 0.25 * ring)], k * 4);
        k++;
      }
    }
    geo.setAttribute("aFrond", new THREE.InstancedBufferAttribute(attr, 4));
    im.frustumCulled = false;
    return im;
  }, [plants, frondsPerPlant, colors, translucencyColor, wind, atmo]);
  useDispose(mesh, mesh.geometry, mesh.material);
  return <primitive object={mesh} />;
};

/** Seeded patches of ferns: clumps that gather at chosen spots rather than an even sprinkle. */
export const fernPatches = (opts: {
  height: HeightFn;
  patches: { center: [number, number]; radius: number; count: number }[];
  size?: [number, number];
  seed?: number;
  exclude?: (x: number, z: number) => boolean;
}): FernSpec[] => {
  const rnd = mulberry32(opts.seed ?? 17);
  const [s0, s1] = opts.size ?? [0.45, 0.95];
  const out: FernSpec[] = [];
  opts.patches.forEach((patch) => {
    for (let i = 0; i < patch.count; i++) {
      const a = rnd() * Math.PI * 2;
      const r = patch.radius * Math.sqrt(rnd());
      const x = patch.center[0] + Math.cos(a) * r;
      const z = patch.center[1] + Math.sin(a) * r;
      const size = (s0 + (s1 - s0) * rnd()) * (1 - 0.35 * (r / patch.radius));
      const seed = Math.floor(rnd() * 1e6);
      if (opts.exclude?.(x, z)) continue;
      out.push({ position: [x, opts.height(x, z) - 0.02, z], size, seed });
    }
  });
  return out;
};
