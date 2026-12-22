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
  /**
   * "dome" (default): lobes fill a flattened-bottom ellipsoid (fair-weather cumulus).
   * "tower": lobes line a column that narrows only near the top, with larger lobes up high, so the
   * silhouette reads as a towering cumulus with a cauliflower crown. `size[1]` is the full tower height.
   */
  shape?: "dome" | "tower";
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
  /**
   * 0 (default) shades each lobe with its own normal. Toward 1 the normal bends toward the cluster's overall
   * ellipsoid, so light and shadow run continuously across the whole cloud and the lobes read as surface
   * relief instead of separate balls.
   */
  normalBlend?: number;
  /** World-space y range over which lobes fade in from transparent (e.g. towers rising out of a cloud sea). */
  baseFade?: [number, number];
  /** Draw order among transparent layers; set above a volumetric sea so faded bases blend over it. */
  renderOrder?: number;
};

const vert = /* glsl */ `
${CELESTIAL_VERTEX_HEADER}
attribute vec4 aLobe; // x: cluster bottom y, y: cluster height, z: seed, w: lobe radius
attribute vec4 aCluster; // xyz: cluster shading centre, w: y squash for the ellipsoid normal
uniform float uDisp; uniform float uNoiseScale; uniform float uNormalBlend;
varying vec3 vN; varying vec3 vLobeN; varying vec3 vW; varying float vH; varying float vSeed; varying float vNoise;
void main() {
  vec4 wp = modelMatrix * instanceMatrix * vec4(position, 1.0);
  vec3 n = normalize(mat3(modelMatrix * instanceMatrix) * normal);
  float nz = fbm3(wp.xyz * uNoiseScale / max(aLobe.w, 0.001) * 6.0 + aLobe.z * 13.0 + vec3(uTime * 0.03, 0.0, 0.0));
  wp.xyz += n * nz * uDisp * aLobe.w;
  vLobeN = n;
  vec3 macro = wp.xyz - aCluster.xyz;
  macro.y *= aCluster.w;
  n = normalize(mix(n, normalize(macro), uNormalBlend));
  vN = n; vW = wp.xyz; vSeed = aLobe.z; vNoise = nz;
  vH = clamp((wp.y - aLobe.x) / max(aLobe.y, 0.001), 0.0, 1.0);
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const frag = /* glsl */ `
${CELESTIAL_FRAGMENT_HEADER}
uniform vec3 uLit; uniform vec3 uShadow; uniform vec3 uAmb; uniform float uSilver; uniform float uSoft; uniform float uOpacity; uniform float uFog; uniform float uLightResp; uniform vec2 uBaseFade;
varying vec3 vN; varying vec3 vLobeN; varying vec3 vW; varying float vH; varying float vSeed; varying float vNoise;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(cameraPosition - vW);
  // edges always follow the lobe's own silhouette, whatever normalBlend does to the shading
  float ndv = clamp(dot(normalize(vLobeN), V), 0.0, 1.0);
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
  if (uBaseFade.y > uBaseFade.x) a *= smoothstep(uBaseFade.x, uBaseFade.y, vW.y);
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
  normalBlend = 0,
  baseFade,
  renderOrder = 0,
}) => {
  const { atmo, time } = useCelestial();
  const camera = useThree((s) => s.camera);
  const lobes = useMemo(() => {
    const out: { c: number; p: THREE.Vector3; r: number; bottom: number; height: number; seed: number; centre: [number, number, number, number] }[] = [];
    clusters.forEach((cl, ci) => {
      const r = mulberry32(cl.seed ?? 100 + ci);
      const count = cl.lobes ?? 14;
      const [sx, sy, sz] = cl.size;
      const tower = cl.shape === "tower";
      // shading centre and y squash of the ellipsoid used by normalBlend
      const centre: [number, number, number, number] = tower
        ? [cl.center[0], cl.center[1] + sy * 0.5, cl.center[2], Math.pow(sx / (sy * 0.5), 2)]
        : [cl.center[0], cl.center[1], cl.center[2], Math.pow(sx / Math.max(sy, 1e-3), 2)];
      for (let i = 0; i < count; i++) {
        if (cl.shape === "tower") {
          // cumulus congestus: a broad base that steps in toward a domed crown, with one or two bulging
          // shoulders on the way up. A quarter of the lobes are large core lobes that keep the mass solid;
          // the rest line the surface at mixed sizes, so big billows carry small ones.
          const core = i % 4 === 0;
          const t = core ? 0.04 + 0.8 * r() : Math.pow(r(), 0.95);
          const shoulder = 0.16 * Math.sin(t * 9.0 + (cl.seed ?? ci) * 1.7);
          const taper = (1.15 - 0.55 * t + shoulder * (1 - t)) * Math.sqrt(Math.max(0, 1 - Math.pow(t, 5)));
          const ang = r() * Math.PI * 2;
          const rr = core ? 0.3 * r() * taper : (0.72 + 0.28 * r()) * taper;
          const size = r();
          const rad = core
            ? Math.min(sx, sz) * (0.5 + 0.12 * r()) * (0.45 + 0.55 * taper)
            : Math.min(sx, sz) * (0.16 + 0.34 * size * size) * (0.75 + 0.35 * taper);
          out.push({
            c: ci,
            p: new THREE.Vector3(cl.center[0] + Math.cos(ang) * rr * sx * 0.62, cl.center[1] + t * sy * 0.9, cl.center[2] + Math.sin(ang) * rr * sz * 0.62),
            r: rad,
            bottom: cl.center[1],
            height: sy,
            seed: r(),
            centre,
          });
          continue;
        }
        // distribute lobes in a flattened-bottom ellipsoid; larger lobes toward the centre-top
        const u = r() * 2 - 1;
        const w = r() * 2 - 1;
        const radial = Math.sqrt(u * u + w * w);
        const x = u * sx * 0.75;
        const z = w * sz * 0.75;
        const yTop = Math.sqrt(Math.max(0, 1 - Math.min(1, radial * radial))) * sy;
        const y = r() * yTop * 0.7;
        const rad = (0.35 + 0.65 * (1 - radial * 0.6)) * Math.min(sx, sz) * (0.32 + r() * 0.22);
        out.push({ c: ci, p: new THREE.Vector3(cl.center[0] + x, cl.center[1] + y, cl.center[2] + z), r: rad, bottom: cl.center[1] - rad * 0.3, height: sy * 1.2, seed: r(), centre });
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
      uNormalBlend: { value: normalBlend },
      uBaseFade: { value: new THREE.Vector2(baseFade?.[0] ?? 0, baseFade?.[1] ?? 0) },
      uDisp: { value: displacement },
      uNoiseScale: { value: noiseScale },
    }),
    [atmo, litColor, shadowColor, ambientColor, silver, softness, opacity, fog, lightResponse, displacement, noiseScale, normalBlend, baseFade?.[0], baseFade?.[1]],
  );

  const mesh = useMemo(() => {
    const geo = new THREE.IcosahedronGeometry(1, detail);
    const lobeAttr = new THREE.InstancedBufferAttribute(new Float32Array(lobes.length * 4), 4);
    geo.setAttribute("aLobe", lobeAttr);
    geo.setAttribute("aCluster", new THREE.InstancedBufferAttribute(new Float32Array(lobes.length * 4), 4));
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
    const clusterAttr = mesh.geometry.getAttribute("aCluster") as THREE.InstancedBufferAttribute;
    order.forEach(({ i }, k) => {
      const l = lobes[i];
      m.makeScale(l.r, l.r * 0.82, l.r).setPosition(l.p.x + off.x, l.p.y + off.y, l.p.z + off.z);
      mesh.setMatrixAt(k, m);
      attr.setXYZW(k, l.bottom + off.y, l.height, l.seed, l.r);
      clusterAttr.setXYZW(k, l.centre[0] + off.x, l.centre[1] + off.y, l.centre[2] + off.z, l.centre[3]);
    });
    clusterAttr.needsUpdate = true;
    mesh.instanceMatrix.needsUpdate = true;
    attr.needsUpdate = true;
  });
  return <primitive object={mesh} renderOrder={renderOrder} />;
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
