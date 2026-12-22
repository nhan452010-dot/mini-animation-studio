import React, { useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { mulberry32 } from "../lib/rng";
import { useStable } from "../lib/useStable";

export type MotesProps = {
  count?: number;
  /** Box [xMin, yMin, zMin, xMax, yMax, zMax]. */
  box: [number, number, number, number, number, number];
  size?: [number, number]; // world-space size range (m)
  color?: string;
  color2?: string;
  intensity?: number;
  rise?: number; // m/s upward drift (wraps inside box)
  sway?: number;
  seed?: number;
};

const vert = /* glsl */ `
attribute vec4 aRand;
uniform float uTime; uniform float uRise; uniform float uSway; uniform vec3 uBoxMin; uniform vec3 uBoxSize; uniform vec2 uSize; uniform float uPixelScale;
varying float vTw; varying float vMix;
void main() {
  vec3 p = position;
  float t = uTime;
  p.y = uBoxMin.y + mod(p.y - uBoxMin.y + t * uRise * (0.5 + aRand.x), uBoxSize.y);
  p.x += sin(t * (0.3 + aRand.y * 0.5) + aRand.z * 6.28) * uSway;
  p.z += cos(t * (0.25 + aRand.x * 0.4) + aRand.w * 6.28) * uSway;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  float s = mix(uSize.x, uSize.y, aRand.w);
  gl_PointSize = s * uPixelScale / -mv.z;
  float edge = smoothstep(0.0, 0.08, (p.y - uBoxMin.y) / uBoxSize.y) * smoothstep(1.0, 0.85, (p.y - uBoxMin.y) / uBoxSize.y);
  vTw = (0.55 + 0.45 * sin(t * (1.2 + aRand.z * 2.5) + aRand.y * 30.0)) * edge;
  vMix = aRand.x;
}
`;
const frag = /* glsl */ `
uniform vec3 uColor; uniform vec3 uColor2; uniform float uIntensity;
varying float vTw; varying float vMix;
void main() {
  vec2 c = gl_PointCoord - 0.5;
  float d = length(c) * 2.0;
  float core = exp(-d * d * 10.0);
  float halo = exp(-d * d * 2.5) * 0.35;
  float a = (core + halo) * smoothstep(1.0, 0.7, d);
  vec3 col = mix(uColor, uColor2, vMix) * uIntensity * vTw;
  gl_FragColor = vec4(col * a, a * vTw);
}
`;

/** Luminous floating motes / seeds of light (additive point sprites, frame-deterministic drift). */
export const Motes: React.FC<MotesProps> = ({
  count = 400,
  box: boxProp,
  size = [0.04, 0.12],
  color = "#ffe2a0",
  color2 = "#fff6e0",
  intensity = 4,
  rise = 0.08,
  sway = 0.25,
  seed = 5,
}) => {
  const box = useStable(boxProp);
  const { time } = useCelestial();
  const geometry = useMemo(() => {
    const r = mulberry32(seed);
    const p = new Float32Array(count * 3);
    const a = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) {
      p[i * 3] = box[0] + (box[3] - box[0]) * r();
      p[i * 3 + 1] = box[1] + (box[4] - box[1]) * r();
      p[i * 3 + 2] = box[2] + (box[5] - box[2]) * r();
      a.set([r(), r(), r(), r()], i * 4);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(p, 3));
    g.setAttribute("aRand", new THREE.BufferAttribute(a, 4));
    return g;
  }, [count, box, seed]);
  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uRise: { value: rise },
      uSway: { value: sway },
      uBoxMin: { value: new THREE.Vector3(box[0], box[1], box[2]) },
      uBoxSize: { value: new THREE.Vector3(box[3] - box[0], box[4] - box[1], box[5] - box[2]) },
      uSize: { value: new THREE.Vector2(...size) },
      uPixelScale: { value: 1000 },
      uColor: { value: new THREE.Color(color) },
      uColor2: { value: new THREE.Color(color2) },
      uIntensity: { value: intensity },
    }),
    [rise, sway, box, size, color, color2, intensity],
  );
  useLayoutEffect(() => {
    uniforms.uTime.value = time;
  });
  return (
    <points geometry={geometry} frustumCulled={false}
      onBeforeRender={(renderer, _s, camera) => {
        const cam = camera as THREE.PerspectiveCamera;
        const h = renderer.getDrawingBufferSize(new THREE.Vector2()).y;
        uniforms.uPixelScale.value = h / (2 * Math.tan(THREE.MathUtils.degToRad(cam.fov) / 2));
      }}
    >
      <shaderMaterial args={[{ uniforms, vertexShader: vert, fragmentShader: frag, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }]} />
    </points>
  );
};
