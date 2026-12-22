import React, { useMemo } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";
import { Reflector } from "three/examples/jsm/objects/Reflector.js";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER } from "../lib/atmosphere";

/**
 * Mirror-still astral water: a true planar reflection (three.js Reflector, re-rendered for each frame from
 * the mirrored camera) perturbed by faint swell noise and by glowing ripple rings that expand from where
 * LUMI stands. Fresnel-weighted, with CELESTIAL aerial perspective. Deterministic (uTime from the world).
 */
export type AstralWaterProps = {
  size?: number;
  y?: number;
  /** Ripple source on the surface (x, z). */
  ripple?: [number, number];
  rippleColor?: string;
  tint?: string;
  /** Reflection buffer resolution relative to the canvas (0.5 = half). */
  resolution?: number;
  /** MSAA samples for the reflection buffer (thin bright edges alias without it). */
  multisample?: number;
};

const vert = /* glsl */ `
uniform mat4 textureMatrix;
varying vec4 vUv; varying vec3 vW;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vW = w.xyz;
  vUv = textureMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * viewMatrix * w;
}
`;

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 color; uniform sampler2D tDiffuse; uniform vec2 uRipple; uniform vec3 uRippleColor; uniform vec3 uTint; uniform vec2 uTexel;
varying vec4 vUv; varying vec3 vW;
void main() {
  vec2 d = vW.xz - uRipple;
  float r = length(d);
  // Anti-aliasing: the pixel footprint in metres. Ring glow is never thinner than ~1.5 px (energy kept), and
  // the ripple wobble (period ~0.9 m) fades out where it would be sub-pixel, so thin lines cannot shimmer.
  float fw = max(fwidth(r), 1e-4);
  float gw = max(0.11, fw * 1.5);
  float gNorm = 0.11 / gw;
  float waveAA = smoothstep(0.25, 0.08, fw);
  float wave = 0.0;
  float glow = 0.0;
  for (int k = 0; k < 3; k++) {
    float life = fract(uTime * 0.22 + float(k) / 3.0);
    float rk = life * 9.0;
    float fade = (1.0 - life) * smoothstep(0.0, 0.06, life);
    float x = r - rk;
    wave += sin(x * 7.0) * exp(-abs(x) * 2.2) * fade * waveAA;
    glow += exp(-abs(x) / gw) * gNorm * fade * fade;
  }
  float swell = snoise(vec3(vW.xz * 0.08, uTime * 0.05)) + 0.5 * snoise(vec3(vW.xz * 0.31 + 4.0, uTime * 0.09));
  vec2 offs = (r > 1e-3 ? d / r : vec2(0.0)) * wave * 0.018 + vec2(swell, -swell) * 0.0035;
  vec4 uvp = vUv;
  uvp.xy += offs * uvp.w;
  // 4-tap tent filter at ±0.5 texel (bilinear taps): a slightly soft mirror, so thin bright features in the
  // reflection buffer (rings, crystal edges) do not alias from frame to frame. Point stars stay round.
  vec4 tx = vec4(uTexel * uvp.w, 0.0, 0.0);
  vec3 refl = 0.25 * (texture2DProj(tDiffuse, uvp + vec4(tx.x, tx.y, 0.0, 0.0)).rgb
                    + texture2DProj(tDiffuse, uvp + vec4(-tx.x, tx.y, 0.0, 0.0)).rgb
                    + texture2DProj(tDiffuse, uvp + vec4(tx.x, -tx.y, 0.0, 0.0)).rgb
                    + texture2DProj(tDiffuse, uvp + vec4(-tx.x, -tx.y, 0.0, 0.0)).rgb);
  vec3 V = normalize(cameraPosition - vW);
  float fres = 0.55 + 0.45 * pow(1.0 - clamp(V.y, 0.0, 1.0), 4.0);
  vec3 col = refl * fres * uTint + color * (1.0 - fres) * 0.25;
  col += uRippleColor * glow * 0.55;
  col = applyCelestialAtmosphere(col, vW);
  gl_FragColor = vec4(col, 1.0);
}
`;

export const AstralWater: React.FC<AstralWaterProps> = ({ size = 4000, y = 0, ripple = [0, 0], rippleColor = "#9FE6E0", tint = "#C8D2FF", resolution = 0.5, multisample = 4 }) => {
  const { atmo } = useCelestial();
  const { size: canvas, viewport } = useThree();
  const w = Math.max(256, Math.round(canvas.width * viewport.dpr * resolution));
  const h = Math.max(256, Math.round(canvas.height * viewport.dpr * resolution));
  const mirror = useMemo(() => {
    // Subdivided on purpose: a 2-triangle plane thousands of metres wide is clipped by the near plane, and the
    // interpolated varyings (world position, projective reflection coords) then jitter from frame to frame as
    // the camera moves, which shows up as the whole reflection and the ripple rings wobbling (local flicker).
    const geo = new THREE.PlaneGeometry(size, size, 256, 256);
    const r = new Reflector(geo, {
      textureWidth: w,
      textureHeight: h,
      clipBias: 0.002,
      multisample,
      color: 0x0b0e2a,
      shader: {
        name: "CelestialAstralWater",
        uniforms: {
          color: { value: null },
          tDiffuse: { value: null },
          textureMatrix: { value: null },
          uRipple: { value: new THREE.Vector2() },
          uRippleColor: { value: new THREE.Color() },
          uTint: { value: new THREE.Color() },
          uTexel: { value: new THREE.Vector2(0.5 / w, 0.5 / h) },
        },
        vertexShader: vert,
        fragmentShader: frag,
      },
    });
    const mat = r.material as THREE.ShaderMaterial;
    Object.assign(mat.uniforms, atmo); // share the world's atmosphere uniforms by reference
    r.rotation.x = -Math.PI / 2;
    return r;
  }, [size, w, h, atmo, multisample]);
  const mat = mirror.material as THREE.ShaderMaterial;
  mat.uniforms.uRipple.value.set(ripple[0], ripple[1]);
  mat.uniforms.uRippleColor.value.set(rippleColor);
  mat.uniforms.uTint.value.set(tint);
  mirror.position.y = y;
  return <primitive object={mirror} />;
};
