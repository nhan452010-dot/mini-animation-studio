import React, { useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, useVideoConfig } from "remotion";
import { StudioCanvas } from "../../../../core/render/components/StudioCanvas";
import { NOISE_GLSL } from "../shaders/noise.glsl";

export type CloudVeilTone = { lit: string; shadow: string };

export type CloudVeilProps = {
  /** 0 = clear, 1 = the frame is completely inside the cloud (safe to cut underneath). */
  cover: number;
  /** Forward distance flown through the cloud, in layer spacings. Must move monotonically. */
  travel: number;
  /** Upward shift of the cloud on screen (camera pitching down), in frame heights. */
  rise?: number;
  /** Blend between the tone of the world being left (0) and the world being entered (1). */
  tone: number;
  from: CloudVeilTone;
  to: CloudVeilTone;
  /** Guiding light inside the cloud: position in frame units (0..1, y down), radius (frame heights), strength. */
  light?: { x: number; y: number; radius: number; strength: number; color: string };
};

const vert = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy * 2.0, 0.0, 1.0); }
`;

const frag = /* glsl */ `
${NOISE_GLSL}
uniform float uCover, uTravel, uRise, uTone, uAspect;
uniform vec3 uLitA, uShA, uLitB, uShB, uLightCol;
uniform vec4 uLight; // xy position, z radius, w strength
varying vec2 vUv;

const int LAYERS = 5;

// rounded billows with fine wisps between them
float cloudNoise(vec3 p) {
  float billow = 0.42 - 0.75 * abs(snoise(p * 0.8)) - 0.3 * abs(snoise(p * 1.9 + 4.0));
  return billow * 0.6 + fbm3(p * 1.2 + 9.0) * 0.6;
}

void main() {
  vec2 p = vec2((vUv.x - 0.5) * uAspect, vUv.y - 0.5);
  // Fly-through: each layer grows from far to near and is replaced, invisibly, when its weight reaches zero.
  float dens = 0.0, weight = 0.0, relief = 0.0;
  for (int i = 0; i < LAYERS; i++) {
    float cycle = uTravel / float(LAYERS) + float(i) / float(LAYERS);
    float depth = fract(cycle);
    float id = floor(cycle) * 7.3 + float(i) * 19.7;
    float w = pow(sin(3.14159 * depth), 2.0);
    float zoom = mix(5.2, 0.9, pow(depth, 0.7));
    vec2 q = p * zoom + vec2(0.0, -uRise * zoom);
    float n = cloudNoise(vec3(q, id));
    // slope toward the light from above: puffy tops catch light, undersides fall into shade
    float up = cloudNoise(vec3(q + vec2(0.05, 0.13), id));
    dens += n * w;
    relief += (n - up) * w;
    weight += w;
  }
  dens = dens / weight * 0.5 + 0.5;
  relief = relief / weight;
  float edge = mix(0.78, 0.02, uCover);
  float a = smoothstep(edge, edge + 0.34, dens);
  a = mix(a, 1.0, smoothstep(0.8, 1.0, uCover)); // guarantees a closed frame at cover = 1
  float shade = relief * 1.7 + (dens - 0.5) * 0.7 + p.y * 0.35;
  float light = 0.52 + 0.46 * shade / (0.32 + abs(shade)); // soft shoulder: no clipped, flat patches
  vec3 col = mix(mix(uShA, uLitA, light), mix(uShB, uLitB, light), uTone);
  // guiding light scattered through the cloud: a tight core and a wide halo, broken up by density
  vec2 lp = vec2((uLight.x - 0.5) * uAspect, 0.5 - uLight.y);
  float d = length(p - lp) / max(uLight.z, 1e-3);
  float glow = (exp(-d * d * 9.0) + 0.38 * exp(-d * 1.7)) * uLight.w * (0.75 + 0.5 * dens);
  col = 1.0 - (1.0 - col) * (1.0 - clamp(uLightCol * glow, 0.0, 1.0));
  // half-LSB ordered-free hash dither against banding in the smooth interior
  col += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0;
  gl_FragColor = vec4(col, a);
}
`;

const VeilQuad: React.FC<CloudVeilProps & { aspect: number }> = ({ cover, travel, rise = 0, tone, from, to, light, aspect }) => {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          uCover: { value: 0 },
          uTravel: { value: 0 },
          uRise: { value: 0 },
          uTone: { value: 0 },
          uAspect: { value: aspect },
          uLitA: { value: new THREE.Vector3() },
          uShA: { value: new THREE.Vector3() },
          uLitB: { value: new THREE.Vector3() },
          uShB: { value: new THREE.Vector3() },
          uLightCol: { value: new THREE.Vector3() },
          uLight: { value: new THREE.Vector4() },
        },
        vertexShader: vert,
        fragmentShader: frag,
        transparent: true,
        depthTest: false,
        depthWrite: false,
      }),
    [aspect],
  );
  const u = material.uniforms;
  // colours are authored and blended in display space: this layer sits above the graded scene
  const set = (target: THREE.IUniform, hex: string) => {
    const c = new THREE.Color(hex).convertLinearToSRGB();
    (target.value as THREE.Vector3).set(c.r, c.g, c.b);
  };
  u.uCover.value = cover;
  u.uTravel.value = travel;
  u.uRise.value = rise;
  u.uTone.value = tone;
  set(u.uLitA, from.lit);
  set(u.uShA, from.shadow);
  set(u.uLitB, to.lit);
  set(u.uShB, to.shadow);
  set(u.uLightCol, light?.color ?? "#ffffff");
  (u.uLight.value as THREE.Vector4).set(light?.x ?? 0.5, light?.y ?? 0.5, light?.radius ?? 0.2, light?.strength ?? 0);
  return (
    <mesh frustumCulled={false} material={material}>
      <planeGeometry args={[1, 1]} />
    </mesh>
  );
};

/**
 * World-to-world transition layer: the camera flies through a cloud. Several noise layers approach the lens,
 * close over the frame (cover = 1 hides the cut) and open onto the next world while the light changes tone.
 * A pure function of its props, so it is deterministic and reusable between any two scenes.
 */
export const CloudVeil: React.FC<CloudVeilProps> = (props) => {
  const { width, height } = useVideoConfig();
  if (props.cover <= 0) return null;
  return (
    <AbsoluteFill>
      <StudioCanvas gl={{ alpha: true, antialias: false }}>
        <VeilQuad {...props} aspect={width / height} />
      </StudioCanvas>
    </AbsoluteFill>
  );
};
