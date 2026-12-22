import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { mulberry32 } from "../lib/rng";
import { createNoise } from "../lib/noise";
import type { HeightFn } from "./Terrain";
import { useDispose, useStable } from "../lib/useStable";

export type GrassProps = {
  height: HeightFn;
  /** Axis-aligned XZ region [xMin, zMin, xMax, zMax] to populate. */
  region: [number, number, number, number];
  count: number;
  /**
   * Centre of the density falloff, near the camera path. Keep it fixed during a shot: a moving centre re-seeds part
   * of the field on every frame, so blades pop, and rebuilding it is the slowest part of a frame.
   */
  focus: [number, number];
  densityFalloff?: number;
  bladeHeight?: [number, number];
  bladeWidth?: number;
  /** [root, mid, tip] colours. */
  colors?: [string, string, string];
  hueJitter?: number;
  seed?: number;
  windDir?: [number, number];
  windBase?: number;
  gust?: number;
  gustScale?: number;
  gustSpeed?: number;
  translucency?: number;
  translucencyColor?: string;
  exclude?: (x: number, z: number) => boolean;
  rim?: number;
  cloudShadow?: boolean;
  /** Optional view wedge: only populate inside the camera's horizontal FOV (+margin). */
  wedge?: { origin: [number, number]; yawDeg: number; halfAngleDeg: number; near?: number; far: number };
};

const SEGMENTS = 5;
const PATCH_SIZE = 256;
const BLADES_PER_ROW = PATCH_SIZE * 2;
const VERTICES_PER_BLADE = (SEGMENTS + 1) * 2;

const makePatchGeometry = (rootCol: THREE.Color, midCol: THREE.Color, tipCol: THREE.Color) => {
  const verts: number[] = [];
  const uvs: number[] = [];
  const cols: number[] = [];
  const idx: number[] = [];
  const c = new THREE.Color();
  for (let blade = 0; blade < PATCH_SIZE; blade++) {
    for (let i = 0; i <= SEGMENTS; i++) {
      const f = i / SEGMENTS;
      const w = 0.5 * Math.pow(1 - f, 0.9) * (i === SEGMENTS ? 0 : 1);
      // slight cupping: edges forward
      verts.push(-w, f, 0.04 * w, w, f, 0.04 * w);
      uvs.push(0, f, 1, f);
      if (f < 0.45) c.copy(rootCol).lerp(midCol, THREE.MathUtils.smoothstep(f, 0, 0.45));
      else c.copy(midCol).lerp(tipCol, THREE.MathUtils.smoothstep(f, 0.45, 1));
      cols.push(c.r, c.g, c.b, c.r, c.g, c.b);
    }
    for (let i = 0; i < SEGMENTS; i++) {
      const a = blade * VERTICES_PER_BLADE + i * 2;
      idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(verts, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  g.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3));
  g.setIndex(idx);
  const normals = new Float32Array(verts.length);
  for (let i = 0; i < normals.length; i += 3) {
    normals[i] = 0;
    normals[i + 1] = 0.75;
    normals[i + 2] = 0.66;
  }
  g.setAttribute("normal", new THREE.BufferAttribute(normals, 3));
  return g;
};

/** Instanced, wind-animated celestial grass (MeshLambert + shader hooks; receives real shadows). */
export const Grass: React.FC<GrassProps> = ({
  height,
  region: regionProp,
  count,
  focus: focusProp,
  densityFalloff = 14,
  bladeHeight: bladeHeightProp = [0.35, 0.75],
  bladeWidth = 0.055,
  colors: colorsProp = ["#2f4a22", "#7f9a3c", "#e2cf7e"],
  hueJitter = 0.12,
  seed = 11,
  windDir: windDirProp = [1, 0.35],
  windBase = 0.12,
  gust = 0.35,
  gustScale = 0.045,
  gustSpeed = 1.1,
  translucency = 0.8,
  translucencyColor = "#ffd27a",
  exclude,
  rim = 0.35,
  cloudShadow = true,
  wedge: wedgeProp,
}) => {
  const region = useStable(regionProp);
  const focus = useStable(focusProp);
  const bladeHeight = useStable(bladeHeightProp);
  const colors = useStable(colorsProp);
  const windDir = useStable(windDirProp);
  const wedge = useStable(wedgeProp);
  const { atmo } = useCelestial();
  const wd = useMemo(() => new THREE.Vector2(...windDir).normalize(), [windDir]);
  const uniforms = useMemo(
    () => ({
      uWindDir: { value: new THREE.Vector3(wd.x, 0, wd.y) },
      uWindBase: { value: windBase },
      uGust: { value: gust },
      uGustScale: { value: gustScale },
      uGustSpeed: { value: gustSpeed },
      uTrans: { value: translucency },
      uTransColor: { value: new THREE.Color(translucencyColor) },
    }),
    [wd, windBase, gust, gustScale, gustSpeed, translucency, translucencyColor],
  );

  const { geometry, material, blades } = useMemo(() => {
    const geometry = makePatchGeometry(new THREE.Color(colors[0]), new THREE.Color(colors[1]), new THREE.Color(colors[2]));
    const rnd = mulberry32(seed);
    const n = createNoise(seed + 3);
    // One draw instance per patch. Three RGBA texels per blade, in placement order:
    // root + cos(yaw), shape, tint + sin(yaw). Unused slots have zero height and width.
    const rows = Math.max(1, Math.ceil(count / BLADES_PER_ROW));
    const data = new Float32Array(rows * BLADES_PER_ROW * 12);
    let placed = 0;
    let guard = 0;
    while (placed < count && guard < count * 40) {
      guard++;
      let x: number;
      let z: number;
      if (wedge) {
        // area-uniform sampling inside a wedge (distance ~ sqrt for uniform density)
        const nr = wedge.near ?? 0.5;
        const dist = Math.sqrt(nr * nr + (wedge.far * wedge.far - nr * nr) * rnd());
        const ang = THREE.MathUtils.degToRad(wedge.yawDeg + (rnd() * 2 - 1) * wedge.halfAngleDeg);
        x = wedge.origin[0] + Math.sin(ang) * dist;
        z = wedge.origin[1] - Math.cos(ang) * dist;
      } else {
        x = region[0] + (region[2] - region[0]) * rnd();
        z = region[1] + (region[3] - region[1]) * rnd();
      }
      const d = Math.hypot(x - focus[0], z - focus[1]);
      const keep = 1 / (1 + Math.pow(d / densityFalloff, 2));
      if (rnd() > keep) continue;
      if (exclude && exclude(x, z)) continue;
      const clump = n.fbm2(x * 0.09, z * 0.09, 3) * 0.5 + 0.5;
      if (rnd() > 0.35 + clump * 0.9) continue;
      const y = height(x, z);
      const angle = rnd() * Math.PI * 2;
      const base = placed * 12;
      data[base] = x;
      data[base + 1] = y - 0.02;
      data[base + 2] = z;
      data[base + 3] = Math.cos(angle);
      const hgt = THREE.MathUtils.lerp(bladeHeight[0], bladeHeight[1], Math.pow(rnd(), 0.8)) * (0.75 + clump * 0.45);
      const widen = 1 + d / 30;
      data[base + 4] = hgt;
      data[base + 5] = bladeWidth * (0.7 + rnd() * 0.6) * widen;
      data[base + 6] = rnd(); // random phase
      data[base + 7] = (rnd() - 0.5) * 0.5; // static lean
      const hj = (n.fbm2(x * 0.02 + 9, z * 0.02, 3)) * hueJitter;
      data[base + 8] = 1 + hj * 0.6 + (rnd() - 0.5) * 0.08;
      data[base + 9] = 1 + hj * 0.25;
      data[base + 10] = 1 - hj * 0.8 + (rnd() - 0.5) * 0.08;
      data[base + 11] = Math.sin(angle);
      placed++;
    }
    geometry.instanceCount = Math.ceil(placed / PATCH_SIZE);
    const blades = new THREE.DataTexture(data, BLADES_PER_ROW * 3, rows, THREE.RGBAFormat, THREE.FloatType);
    blades.needsUpdate = true;
    const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
    patchCelestialMaterial(mat, atmo, {
      rim,
      key: "grass",
      cloudShadow,
      hooks: {
        uniforms: { ...uniforms, uBlades: { value: blades } },
        vertexHead: /* glsl */ `
          uniform highp sampler2D uBlades;
          uniform vec3 uWindDir; uniform float uWindBase; uniform float uGust; uniform float uGustScale; uniform float uGustSpeed;
          varying float vGrassH; varying float vBend;
        `,
        beginNormal: /* glsl */ `
          int blade = gl_InstanceID * ${PATCH_SIZE} + gl_VertexID / ${VERTICES_PER_BLADE};
          ivec2 addr = ivec2((blade % ${BLADES_PER_ROW}) * 3, blade / ${BLADES_PER_ROW});
          vec4 placement = texelFetch(uBlades, addr, 0);
          vec4 aShape = texelFetch(uBlades, addr + ivec2(1, 0), 0);
          vec4 tint = texelFetch(uBlades, addr + ivec2(2, 0), 0);
          vec3 root = placement.xyz;
          mat2 yaw = mat2(placement.w, -tint.w, tint.w, placement.w);
          objectNormal.xz = yaw * objectNormal.xz;
          vColor.rgb *= tint.rgb;
        `,
        beginVertex: /* glsl */ `
          {
            float f = uv.y;
            float H = aShape.x;
            transformed.x *= aShape.y;
            transformed.z *= aShape.y;
            transformed.y *= H;
            vec2 localWind = transpose(yaw) * uWindDir.xz;
            vec2 rp = root.xz;
            float g = snoise(vec3(rp * uGustScale - uWindDir.xz * uTime * uGustSpeed * uGustScale * 8.0, uTime * 0.12));
            float g2 = snoise(vec3(rp * uGustScale * 3.1 + 7.0 - uWindDir.xz * uTime * uGustSpeed * uGustScale * 14.0, uTime * 0.3));
            float gustAmt = smoothstep(-0.35, 0.9, g) * uGust + g2 * 0.08;
            float flutter = sin(uTime * 3.3 + aShape.z * 6.2831 + dot(rp, uWindDir.xz) * 1.7) * 0.05;
            float w = uWindBase + gustAmt + flutter;
            vec2 lean = vec2(aShape.w, aShape.w * 0.6);
            vec2 T = localWind * w + lean * 0.5;
            float k = f * f;
            transformed.xz += T * H * k;
            transformed.y -= length(T) * H * k * 0.45;
            transformed.xz = yaw * transformed.xz;
            transformed += root;
            vGrassH = f;
            vBend = gustAmt;
          }
        `,
        fragmentHead: /* glsl */ `
          varying float vGrassH; varying float vBend;
          uniform float uTrans; uniform vec3 uTransColor;
        `,
        fragmentFinal: /* glsl */ `
          {
            vec3 Vd = normalize(vCWorldPos - cameraPosition);
            float back = pow(clamp(dot(Vd, uSunDir), 0.0, 1.0), 3.0);
            float side = pow(clamp(dot(Vd, uSunDir) * 0.5 + 0.5, 0.0, 1.0), 2.0);
            vec3 trans = uTransColor * uSunColor * uSunIntensity * 0.3183 * (back * 0.8 + side * 0.15) * vGrassH * vGrassH * uTrans;
            gl_FragColor.rgb += trans;
            // wind sheen: bent blades catch more sky light
            gl_FragColor.rgb *= 1.0 + vBend * 0.25 * vGrassH;
            // root occlusion
            gl_FragColor.rgb *= mix(0.55, 1.0, smoothstep(0.0, 0.5, vGrassH));
          }
        `,
      },
    });
    mat.onBeforeCompile = ((orig) => (shader: THREE.WebGLProgramParametersWithUniforms, r: THREE.WebGLRenderer) => {
      orig(shader, r);
      // keep the up-biased grass normal on back faces (avoid dark flipped normals)
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <normal_fragment_begin>",
        "#include <normal_fragment_begin>\n#ifdef DOUBLE_SIDED\nnormal *= faceDirection;\n#endif",
      );
    })(mat.onBeforeCompile);
    return { geometry, material: mat, blades };
  }, [height, region, count, focus, densityFalloff, bladeHeight, bladeWidth, colors, hueJitter, seed, exclude, atmo, uniforms, rim, wedge, cloudShadow]);

  const mesh = useMemo(() => {
    const field = new THREE.Mesh(geometry, material);
    field.frustumCulled = false;
    field.receiveShadow = true;
    return field;
  }, [geometry, material]);

  useDispose(geometry, material, blades);
  return <primitive object={mesh} />;
};
