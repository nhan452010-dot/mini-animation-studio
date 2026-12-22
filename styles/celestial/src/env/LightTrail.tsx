import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";

/**
 * Luminous ribbon trail: a camera-facing strip through a list of past positions (oldest first), tapering
 * and fading toward its tail, with soft flowing noise. Additive. Positions are computed by the caller from
 * the same deterministic motion function that moves the emitter, so the trail is a pure function of frame.
 */
export type LightTrailProps = {
  points: [number, number, number][];
  /** Camera position for this frame (passed explicitly so the strip never lags the camera rig). */
  eye: [number, number, number];
  width?: number;
  color?: string;
  intensity?: number;
};

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uColor; uniform float uI;
varying vec2 vUv;
void main() {
  float across = 1.0 - abs(vUv.y * 2.0 - 1.0);
  float head = vUv.x; // 0 tail → 1 head
  float flow = 0.7 + 0.3 * snoise(vec3(vUv.x * 9.0 - uTime * 2.2, vUv.y * 2.0, 0.0));
  float a = pow(across, 1.8) * pow(head, 1.4) * flow * uI;
  float core = pow(across, 8.0) * head;
  // rounded head: the ribbon closes softly instead of ending on a straight edge
  float cap = smoothstep(0.0, 0.05, 1.0 - head);
  a *= cap; core *= cap;
  gl_FragColor = vec4(uColor * a + vec3(1.0) * core * 0.6 * uI, 1.0);
}
`;
const vert = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }
`;

export const LightTrail: React.FC<LightTrailProps> = ({ points, eye, width = 0.35, color = "#FFD9A0", intensity = 1.2 }) => {
  const { atmo } = useCelestial();
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { ...atmo, uColor: { value: new THREE.Color(color) }, uI: { value: intensity } },
        vertexShader: vert,
        fragmentShader: frag,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        side: THREE.DoubleSide,
      }),
    [atmo, color, intensity],
  );
  const n = points.length;
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 2 * 3), 3));
    const uv = new Float32Array(n * 2 * 2);
    const idx: number[] = [];
    for (let i = 0; i < n; i++) {
      uv.set([i / (n - 1), 0, i / (n - 1), 1], i * 4);
      if (i < n - 1) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    }
    g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    g.setIndex(idx);
    return g;
  }, [n]);
  // rebuild the strip for this frame (camera-facing, width tapering to the tail)
  const pos = geometry.attributes.position as THREE.BufferAttribute;
  const p = new THREE.Vector3();
  const tan = new THREE.Vector3();
  const toCam = new THREE.Vector3();
  const side = new THREE.Vector3();
  for (let i = 0; i < n; i++) {
    p.fromArray(points[i]);
    const a = new THREE.Vector3().fromArray(points[Math.max(0, i - 1)]);
    const b = new THREE.Vector3().fromArray(points[Math.min(n - 1, i + 1)]);
    tan.subVectors(b, a).normalize();
    toCam.set(eye[0] - p.x, eye[1] - p.y, eye[2] - p.z).normalize();
    side.crossVectors(tan, toCam).normalize();
    const w = width * (0.15 + 0.85 * Math.pow(i / (n - 1), 0.7));
    pos.setXYZ(i * 2, p.x + side.x * w, p.y + side.y * w, p.z + side.z * w);
    pos.setXYZ(i * 2 + 1, p.x - side.x * w, p.y - side.y * w, p.z - side.z * w);
  }
  pos.needsUpdate = true;
  geometry.computeBoundingSphere();
  return <mesh geometry={geometry} material={material} frustumCulled={false} renderOrder={7} />;
};
