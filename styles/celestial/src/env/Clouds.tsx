import React, { useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";
import { useCelestial } from "../world";
import { CELESTIAL_FRAGMENT_HEADER, CELESTIAL_VERTEX_HEADER } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";

export type CloudCluster = {
  center: [number, number, number];
  /** Half-extents of the cluster ellipsoid. */
  size: [number, number, number];
  lobes?: number;
  seed?: number;
};

export type CloudFieldProps = {
  clusters: CloudCluster[];
  litColor?: string;
  shadowColor?: string;
  ambientColor?: string;
  silver?: number;
  softness?: number;
  /** Drift velocity in m/s (applied to all clusters). */
  drift?: [number, number, number];
  displacement?: number;
  noiseScale?: number;
  opacity?: number;
  fog?: number;
  detail?: number;
  /**
   * 0 (default) keeps the art-directed lit/shadow colours as authored for a shot. 1 multiplies them by the
   * scene's sun and ambient light, so the same clouds respond to any lighting preset (night, sunset…).
   */
  lightResponse?: number;
};

const vert = /* glsl */ `
${CELESTIAL_VERTEX_HEADER}
attribute vec4 aLobe; // x: cluster bottom y, y: cluster height, z: seed, w: lobe radius
uniform float uDisp; uniform float uNoiseScale;
varying vec3 vN; varying vec3 vW; varying float vH; varying float vSeed; varying float vNoise;
void main() {
  vec4 wp = modelMatrix * instanceMatrix * vec4(position, 1.0);
  vec3 n = normalize(mat3(modelMatrix * instanceMatrix) * normal);
  float nz = fbm3(wp.xyz * uNoiseScale / max(aLobe.w, 0.001) * 6.0 + aLobe.z * 13.0 + vec3(uTime * 0.03, 0.0, 0.0));
  wp.xyz += n * nz * uDisp * aLobe.w;
  vN = n; vW = wp.xyz; vSeed = aLobe.z; vNoise = nz;
  vH = clamp((wp.y - aLobe.x) / max(aLobe.y, 0.001), 0.0, 1.0);
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uLit; uniform vec3 uShadow; uniform vec3 uAmb; uniform float uSilver; uniform float uSoft; uniform float uOpacity; uniform float uFog; uniform float uLightResp;
varying vec3 vN; varying vec3 vW; varying float vH; varying float vSeed; varying float vNoise;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  float ndv = clamp(dot(N, V), 0.0, 1.0);
  float ndl = dot(N, uSunDir);
  float wrap = clamp((ndl + 0.55) / 1.55, 0.0, 1.0);
  float lightAmt = wrap * 0.75 + vH * 0.35 + vNoise * 0.25;
  // optional scene-light response: key from the sun, fill from the sky ambient (reference: sun 3.0, ambient 1.5)
  vec3 skyFill = uAmbientSky * (uAmbientIntensity / 1.5);
  vec3 litC = mix(uLit, uLit * (uSunColor * (uSunIntensity / 3.0) * 0.85 + skyFill * 0.3), uLightResp);
  vec3 shC = mix(uShadow, uShadow * skyFill, uLightResp);
  vec3 ambC = mix(uAmb, uAmb * skyFill, uLightResp);
  vec3 col = mix(shC, litC, smoothstep(0.05, 1.0, lightAmt));
  col = mix(col, ambC, (1.0 - vH) * 0.25);
  // forward scattering: bright silver lining when the sun is behind the cloud
  float fwd = pow(clamp(dot(-V, uSunDir), 0.0, 1.0), 6.0);
  float rim = pow(1.0 - ndv, 2.5);
  col += uSunColor * uSunIntensity * 0.25 * rim * fwd * uSilver;
  col += litC * rim * 0.15;
  // soft, eroded edges
  float edge = smoothstep(0.0, uSoft, ndv + vNoise * 0.22 - 0.06);
  float a = edge * uOpacity;
  if (a < 0.01) discard;
  vec3 fogged = applyCelestialAtmosphere(col, vW);
  col = mix(col, fogged, uFog);
  gl_FragColor = vec4(col, a);
}
`;

/** Stylised 3D cumulus: noise-displaced lobe clusters with soft eroded edges (Cloud approach A). */
export const CloudField: React.FC<CloudFieldProps> = ({
  clusters,
  litColor = "#fff4e2",
  shadowColor = "#a7a4c2",
  ambientColor = "#c9cbe0",
  silver = 1,
  softness = 0.45,
  drift = [0.6, 0, 0],
  displacement = 0.22,
  noiseScale = 0.5,
  opacity = 1,
  fog = 1,
  detail = 3,
  lightResponse = 0,
}) => {
  const { atmo, time } = useCelestial();
  const camera = useThree((s) => s.camera);
  const lobes = useMemo(() => {
    const out: { c: number; p: THREE.Vector3; r: number; bottom: number; height: number; seed: number }[] = [];
    clusters.forEach((cl, ci) => {
      const r = mulberry32(cl.seed ?? 100 + ci);
      const count = cl.lobes ?? 14;
      const [sx, sy, sz] = cl.size;
      for (let i = 0; i < count; i++) {
        // distribute lobes in a flattened-bottom ellipsoid; larger lobes toward the centre-top
        const u = r() * 2 - 1;
        const w = r() * 2 - 1;
        const radial = Math.sqrt(u * u + w * w);
        const x = u * sx * 0.75;
        const z = w * sz * 0.75;
        const yTop = Math.sqrt(Math.max(0, 1 - Math.min(1, radial * radial))) * sy;
        const y = r() * yTop * 0.7;
        const rad = (0.35 + 0.65 * (1 - radial * 0.6)) * Math.min(sx, sz) * (0.32 + r() * 0.22);
        out.push({ c: ci, p: new THREE.Vector3(cl.center[0] + x, cl.center[1] + y, cl.center[2] + z), r: rad, bottom: cl.center[1] - rad * 0.3, height: sy * 1.2, seed: r() });
      }
    });
    return out;
  }, [clusters]);

  const uniforms = useMemo(
    () => ({
      ...atmo,
      uLit: { value: new THREE.Color(litColor) },
      uShadow: { value: new THREE.Color(shadowColor) },
      uAmb: { value: new THREE.Color(ambientColor) },
      uSilver: { value: silver },
      uSoft: { value: softness },
      uOpacity: { value: opacity },
      uFog: { value: fog },
      uLightResp: { value: lightResponse },
      uDisp: { value: displacement },
      uNoiseScale: { value: noiseScale },
    }),
    [atmo, litColor, shadowColor, ambientColor, silver, softness, opacity, fog, lightResponse, displacement, noiseScale],
  );

  const mesh = useMemo(() => {
    const geo = new THREE.IcosahedronGeometry(1, detail);
    const lobeAttr = new THREE.InstancedBufferAttribute(new Float32Array(lobes.length * 4), 4);
    geo.setAttribute("aLobe", lobeAttr);
    const mat = new THREE.ShaderMaterial({ uniforms, vertexShader: vert, fragmentShader: frag, transparent: true, depthWrite: true });
    const im = new THREE.InstancedMesh(geo, mat, lobes.length);
    im.frustumCulled = false;
    return im;
  }, [lobes, uniforms, detail]);

  // Per-frame: drift + back-to-front sort so blending is correct inside an InstancedMesh.
  useLayoutEffect(() => {
    const off = new THREE.Vector3(drift[0] * time, drift[1] * time, drift[2] * time);
    const camPos = camera.position;
    const order = lobes
      .map((l, i) => ({ i, d: l.p.clone().add(off).distanceToSquared(camPos) }))
      .sort((a, b) => b.d - a.d);
    const m = new THREE.Matrix4();
    const attr = mesh.geometry.getAttribute("aLobe") as THREE.InstancedBufferAttribute;
    order.forEach(({ i }, k) => {
      const l = lobes[i];
      m.makeScale(l.r, l.r * 0.82, l.r).setPosition(l.p.x + off.x, l.p.y + off.y, l.p.z + off.z);
      mesh.setMatrixAt(k, m);
      attr.setXYZW(k, l.bottom + off.y, l.height, l.seed, l.r);
    });
    mesh.instanceMatrix.needsUpdate = true;
    attr.needsUpdate = true;
  });
  return <primitive object={mesh} />;
};

/** Scatter helper: a band of clusters along the horizon or a cloud sea. */
export const scatterClusters = (opts: {
  seed: number;
  count: number;
  area: [number, number, number, number]; // xMin, zMin, xMax, zMax
  y: [number, number];
  size: [number, number];
  flatten?: number;
  lobes?: [number, number];
}): CloudCluster[] => {
  const r = mulberry32(opts.seed);
  const out: CloudCluster[] = [];
  for (let i = 0; i < opts.count; i++) {
    const s = opts.size[0] + (opts.size[1] - opts.size[0]) * Math.pow(r(), 1.5);
    out.push({
      center: [opts.area[0] + (opts.area[2] - opts.area[0]) * r(), opts.y[0] + (opts.y[1] - opts.y[0]) * r(), opts.area[1] + (opts.area[3] - opts.area[1]) * r()],
      size: [s * (1.2 + r() * 0.8), s * (opts.flatten ?? 0.55), s * (0.8 + r() * 0.5)],
      lobes: Math.round((opts.lobes?.[0] ?? 10) + ((opts.lobes?.[1] ?? 18) - (opts.lobes?.[0] ?? 10)) * r()),
      seed: Math.floor(r() * 1e6),
    });
  }
  return out;
};
