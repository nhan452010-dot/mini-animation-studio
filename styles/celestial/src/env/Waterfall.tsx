import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";
import { useStable } from "../lib/useStable";

/**
 * Celestial waterfall: an aerated water curtain that follows a ballistic arc off an island lip, with
 * flow-aligned streak noise, ragged edges, forward-scattered sun glow, and a break-up into mist toward
 * the bottom. Paired with <MistPuffs/> (soft billboards) where the water dissolves into the cloud sea.
 * Everything is driven by the shared CELESTIAL clock (uTime), so frames are deterministic.
 */
export type WaterfallProps = {
  /** Centre of the lip where the water leaves the island. */
  origin: [number, number, number];
  /** Horizontal outward direction (x, z) — normalised internally. */
  direction: [number, number];
  width: number;
  /** Vertical length of the visible fall. */
  drop: number;
  /** Horizontal speed at the lip in m/s; sets how far the arc throws. */
  throwSpeed?: number;
  /** Width growth at the bottom (0.6 = 60 % wider). */
  spread?: number;
  /** Streak scroll speed (texture units / s). */
  flow?: number;
  /** Streak density across the curtain. */
  streaks?: number;
  color?: string;
  foamColor?: string;
  opacity?: number;
  /** Where the curtain starts dissolving (0..1 along the drop). */
  breakup?: number;
};

const vert = /* glsl */ `
varying vec2 vUv; varying vec3 vW; varying vec3 vN;
void main() {
  vUv = uv;
  vec4 w = modelMatrix * vec4(position, 1.0);
  vW = w.xyz;
  vN = normalize(mat3(modelMatrix) * normal);
  gl_Position = projectionMatrix * viewMatrix * w;
}
`;

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uColor; uniform vec3 uFoam; uniform float uOpacity; uniform float uFlow; uniform float uStreaks; uniform float uBreak;
varying vec2 vUv; varying vec3 vW; varying vec3 vN;
void main() {
  float x = vUv.x;
  float v = 1.0 - vUv.y; // 0 at the lip, 1 at the bottom
  float t = uTime * uFlow;
  float n1 = snoise(vec3(x * uStreaks, v * 2.6 - t, 0.3));
  float n2 = snoise(vec3(x * uStreaks * 2.7 + 5.0, v * 6.5 - t * 1.7, 1.7));
  float n3 = snoise(vec3(x * uStreaks * 6.0 + 9.0, v * 14.0 - t * 2.4, 4.1));
  float streak = 0.5 + 0.28 * n1 + 0.15 * n2 + 0.07 * n3;
  // ragged, wind-torn edges that widen with the fall
  float side = 0.5 - abs(x - 0.5);
  float edge = smoothstep(0.0, 0.08 + 0.18 * v, side + 0.05 * n2);
  // dissolve into mist: streak threshold rises toward the bottom
  float thr = smoothstep(uBreak, 1.0, v);
  float body = smoothstep(thr * 0.85 - 0.05, thr * 0.85 + 0.25, streak);
  // the sheet tears into separate strands that part further as the water falls
  float strands = smoothstep(-0.45, 0.05, snoise(vec3(x * 3.2, v * 0.7 - t * 0.08, 7.0)) + 0.55 * (1.0 - v) - 0.1);
  body *= mix(1.0, strands, smoothstep(0.08, 0.5, v));
  float lipFade = smoothstep(0.0, 0.015, v);
  float a = clamp(body * edge * lipFade * uOpacity * (0.55 + 0.6 * streak), 0.0, 1.0);

  vec3 V = normalize(cameraPosition - vW);
  vec3 N = normalize(mix(V, vec3(0.0, 1.0, 0.0), 0.25));
  vec3 base = mix(uColor, uFoam, smoothstep(0.42, 0.78, streak) * (0.6 + 0.4 * (1.0 - v)));
  vec3 lit = celestialLight(base, N, 1.0, 1.0);
  // aerated water forward-scatters the sun strongly (bright when back-lit)
  float fwd = pow(max(dot(-V, uSunDir), 0.0), 5.0);
  lit += uSunColor * uSunIntensity * 0.12 * fwd * (0.4 + streak);
  vec3 col = applyCelestialAtmosphere(lit, vW);
  gl_FragColor = vec4(col * a, a);
}
`;

export const Waterfall: React.FC<WaterfallProps> = ({
  origin: originProp,
  direction: directionProp,
  width,
  drop,
  throwSpeed = 3.2,
  spread = 0.7,
  flow = 0.55,
  streaks = 9,
  color = "#BFD6E6",
  foamColor = "#FFFFFF",
  opacity = 0.95,
  breakup = 0.45,
}) => {
  const origin = useStable(originProp);
  const direction = useStable(directionProp);
  const { atmo } = useCelestial();
  const geometry = useMemo(() => {
    const SU = 24;
    const SV = 96;
    const g = new THREE.PlaneGeometry(1, 1, SU, SV);
    const p = g.attributes.position as THREE.BufferAttribute;
    const uv = g.attributes.uv as THREE.BufferAttribute;
    const d = new THREE.Vector2(direction[0], direction[1]).normalize();
    const lat = new THREE.Vector2(-d.y, d.x);
    for (let i = 0; i < p.count; i++) {
      const u = uv.getX(i) - 0.5;
      const v = 1 - uv.getY(i); // 0 top
      const dy = v * drop;
      const tt = Math.sqrt((2 * dy) / 9.81);
      const throwDist = throwSpeed * tt;
      // the curtain bows outward in the middle and fans out as it falls
      const bow = width * 0.12 * (1 - 4 * u * u) * (0.3 + v);
      const w = width * (1 + spread * Math.pow(v, 0.8));
      const out = throwDist + bow;
      p.setXYZ(i, origin[0] + d.x * out + lat.x * u * w, origin[1] - dy, origin[2] + d.y * out + lat.y * u * w);
    }
    g.computeVertexNormals();
    return g;
  }, [origin, direction, width, drop, throwSpeed, spread]);

  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          ...atmo,
          uColor: { value: new THREE.Color(color) },
          uFoam: { value: new THREE.Color(foamColor) },
          uOpacity: { value: opacity },
          uFlow: { value: flow },
          uStreaks: { value: streaks },
          uBreak: { value: breakup },
        },
        vertexShader: vert,
        fragmentShader: frag,
        transparent: true,
        premultipliedAlpha: true,
        depthWrite: false,
        side: THREE.DoubleSide,
      }),
    [atmo, color, foamColor, opacity, flow, streaks, breakup],
  );
  return <mesh geometry={geometry} material={material} renderOrder={4} frustumCulled={false} />;
};

/**
 * Soft billowing mist: camera-facing puffs that rise, expand and fade on a deterministic cycle.
 */
export type MistPuffsProps = {
  center: [number, number, number];
  radius: number;
  count?: number;
  size?: [number, number];
  rise?: number;
  color?: string;
  opacity?: number;
  seed?: number;
  /** Seconds per puff life cycle. */
  period?: number;
};

const mistVert = /* glsl */ `
attribute vec4 aPuff; // x size, y phase, z drift angle, w unused
uniform float uTime; uniform float uRise; uniform float uPeriod;
varying vec2 vUv; varying float vLife; varying vec3 vW;
void main() {
  vUv = uv;
  float life = fract(uTime / uPeriod + aPuff.y);
  vLife = life;
  vec3 c = (instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
  c += vec3(cos(aPuff.z), 0.0, sin(aPuff.z)) * life * uRise * 0.5 + vec3(0.0, life * uRise, 0.0);
  vec3 camRight = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
  vec3 camUp = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
  float s = aPuff.x * (0.6 + 0.8 * life);
  vec3 w = c + (camRight * position.x + camUp * position.y) * s;
  vW = w;
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
}
`;

const mistFrag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uColor; uniform float uOpacity;
varying vec2 vUv; varying float vLife; varying vec3 vW;
void main() {
  vec2 q = vUv - 0.5;
  float r = length(q) * 2.0;
  float n = snoise(vec3(q * 3.0, vLife * 2.0 + vW.x * 0.01)) * 0.25;
  float a = (1.0 - smoothstep(0.2, 1.0, r + n)) * smoothstep(0.0, 0.2, vLife) * (1.0 - smoothstep(0.55, 1.0, vLife)) * uOpacity;
  vec3 V = normalize(cameraPosition - vW);
  vec3 lit = celestialLight(uColor, normalize(V + vec3(0.0, 0.5, 0.0)), 1.0, 1.0);
  lit += uSunColor * uSunIntensity * 0.06 * pow(max(dot(-V, uSunDir), 0.0), 4.0);
  vec3 col = applyCelestialAtmosphere(lit, vW);
  gl_FragColor = vec4(col * a, a);
}
`;

export const MistPuffs: React.FC<MistPuffsProps> = ({
  center: centerProp,
  radius,
  count = 40,
  size: sizeProp = [6, 14],
  rise = 10,
  color = "#F4F7FB",
  opacity = 0.35,
  seed = 7,
  period = 7,
}) => {
  const center = useStable(centerProp);
  const size = useStable(sizeProp);
  const { atmo } = useCelestial();
  const mesh = useMemo(() => {
    const geo = new THREE.PlaneGeometry(1, 1);
    const rnd = mulberry32(seed);
    const attr = new Float32Array(count * 4);
    const m = new THREE.Matrix4();
    const material = new THREE.ShaderMaterial({
      uniforms: { ...atmo, uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity }, uRise: { value: rise }, uPeriod: { value: period } },
      vertexShader: mistVert,
      fragmentShader: mistFrag,
      transparent: true,
      premultipliedAlpha: true,
      depthWrite: false,
    });
    const im = new THREE.InstancedMesh(geo, material, count);
    for (let i = 0; i < count; i++) {
      const a = rnd() * Math.PI * 2;
      const r = Math.sqrt(rnd()) * radius;
      m.makeTranslation(center[0] + Math.cos(a) * r, center[1] + (rnd() - 0.5) * radius * 0.3, center[2] + Math.sin(a) * r);
      im.setMatrixAt(i, m);
      attr[i * 4] = size[0] + rnd() * (size[1] - size[0]);
      attr[i * 4 + 1] = rnd();
      attr[i * 4 + 2] = rnd() * Math.PI * 2;
    }
    geo.setAttribute("aPuff", new THREE.InstancedBufferAttribute(attr, 4));
    im.frustumCulled = false;
    im.renderOrder = 6;
    return im;
  }, [atmo, center, radius, count, size, rise, color, opacity, seed, period]);
  return <primitive object={mesh} />;
};
