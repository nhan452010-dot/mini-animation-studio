import React, { useMemo } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { mulberry32 } from "../lib/rng";
import { useStable } from "../lib/useStable";

/**
 * Ivory Sanctuary architecture kit (original CELESTIAL design): concentric chamfered terraces, a ring of
 * slender fluted columns carrying broken arc lintels, a vertical ring gate with a gilded inner inlay, and a
 * floating seed-of-light orb. Soft limestone (matte, vertex AO + world-space grain/veins), restrained gold.
 */
export type SanctuaryProps = {
  center?: [number, number, number];
  /** Outer radius of the lowest terrace. */
  radius?: number;
  steps?: number;
  stepHeight?: number;
  columns?: number;
  columnHeight?: number;
  /** Indices of columns that are broken (with the break height as a fraction). */
  broken?: Record<number, number>;
  /** Angle (radians, xz-plane, 0 = +x) of the ring gate on the back of the platform. */
  gateAngle?: number;
  gateRadius?: number;
  /** Angle of the open approach side (no columns there). */
  openAngle?: number;
  stoneColors?: [string, string, string];
  goldColor?: string;
  orb?: boolean;
  seed?: number;
};

type Pt = [number, number];

/** Lathe from a 2D (radius, y) profile with per-point AO baked into vertex colours. */
const latheAO = (profile: Pt[], ao: number[], segments: number, base: THREE.Color, phiStart = 0, phiLength = Math.PI * 2) => {
  const g = new THREE.LatheGeometry(
    profile.map(([r, y]) => new THREE.Vector2(r, y)),
    segments,
    phiStart,
    phiLength,
  );
  const n = profile.length;
  const pos = g.attributes.position as THREE.BufferAttribute;
  const col = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    const k = ao[i % n];
    col[i * 3] = base.r * k;
    col[i * 3 + 1] = base.g * k;
    col[i * 3 + 2] = base.b * k;
  }
  g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  g.deleteAttribute("uv");
  return g;
};

/** Closed rounded-rectangle cross-section swept around a vertical circle in the local XY plane (axis z). */
const ringSweep = (R: number, w: number, d: number, round: number, segs: number, color: THREE.Color) => {
  const prof: Pt[] = [];
  const corners: Pt[] = [
    [w / 2 - round, d / 2 - round],
    [-w / 2 + round, d / 2 - round],
    [-w / 2 + round, -d / 2 + round],
    [w / 2 - round, -d / 2 + round],
  ];
  corners.forEach(([cx, cy], ci) => {
    for (let k = 0; k <= 3; k++) {
      const a = (ci * Math.PI) / 2 + (k / 3) * (Math.PI / 2);
      prof.push([cx + Math.cos(a) * round, cy + Math.sin(a) * round]);
    }
  });
  const P = prof.length;
  const pos: number[] = [];
  const col: number[] = [];
  const idx: number[] = [];
  for (let i = 0; i <= segs; i++) {
    const phi = (i / segs) * Math.PI * 2;
    const c = Math.cos(phi);
    const s = Math.sin(phi);
    for (let j = 0; j < P; j++) {
      const [u, v] = prof[j];
      pos.push(c * (R + u), s * (R + u), v);
      const ao = u < -w * 0.3 ? 0.86 : 1.0; // inner face slightly occluded
      col.push(color.r * ao, color.g * ao, color.b * ao);
    }
  }
  for (let i = 0; i < segs; i++) {
    for (let j = 0; j < P; j++) {
      const a = i * P + j;
      const b = i * P + ((j + 1) % P);
      const c2 = (i + 1) * P + j;
      const d2 = (i + 1) * P + ((j + 1) % P);
      idx.push(a, c2, b, b, c2, d2);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
};

type Terraces = { center: [number, number, number]; topY: number; platformR: number; tread: number; stepHeight: number };

const STONE_BLOCK_GLSL = /* glsl */ `
uniform float uStoneScale; uniform vec3 uSanctC; uniform vec4 uTerr; // x topY, y platform radius, z tread, w step height
float sHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
// Terrace masonry: x distance to the nearest block joint (m), y block id, z ring id (0 = platform paving),
// w 1 on the terraces and platform floor, 0 on columns and the gate.
vec4 stoneBlock(vec3 wp, out float side, out vec3 tangent) {
  vec3 lp = wp - uSanctC;
  float r = length(lp.xz);
  float th = atan(lp.z, lp.x);
  tangent = vec3(-sin(th), 0.0, cos(th));
  side = 1.0;
  if (lp.y > uTerr.x + 0.015) return vec4(1.0, 0.0, 0.0, 0.0);
  float k = lp.y > uTerr.x - 0.005 ? 0.0 : ceil((uTerr.x - lp.y - 0.005) / uTerr.w);
  float rRef = r;
  float radial = 1e3;
  if (k < 0.5) {
    // platform paving: concentric courses 1.6 m wide
    float course = floor(r / 1.6);
    radial = min(fract(r / 1.6), 1.0 - fract(r / 1.6)) * 1.6;
    k = -1.0 - course;
  } else {
    rRef = uTerr.y + k * uTerr.z;
  }
  float L = 1.25 + 0.35 * sHash(vec2(k, 1.0));
  float u = th * rRef / L + sHash(vec2(k, 2.0)) * 7.0;
  float f = fract(u);
  side = f < 0.5 ? -1.0 : 1.0;
  float joint = min(min(f, 1.0 - f) * L, radial);
  return vec4(joint, floor(u), k, 1.0);
}`;

const stoneHooks = (scale: number, t: Terraces) => ({
  uniforms: {
    uStoneScale: { value: scale },
    uSanctC: { value: new THREE.Vector3(...t.center) },
    uTerr: { value: new THREE.Vector4(t.topY, t.platformR, t.tread, t.stepHeight) },
  },
  fragmentHead: STONE_BLOCK_GLSL,
  // each block sits at a slightly different angle and its edges are worn round, so light picks out the masonry
  // (joints narrower than a pixel fade out instead of breaking into moiré on the grazing platform)
  fragmentNormal: /* glsl */ `
  {
    float jointPx = max(length(dFdx(vCWorldPos)), length(dFdy(vCWorldPos)));
    float side; vec3 tng;
    vec4 b = stoneBlock(vCWorldPos, side, tng);
    if (b.w > 0.5) {
      vec2 id = vec2(b.y, b.z);
      vec3 tilt = vec3(sHash(id + 3.1) - 0.5, 0.0, sHash(id + 5.7) - 0.5) * 0.1;
      float bevel = (1.0 - smoothstep(0.0, 0.06, b.x)) * (1.0 - smoothstep(0.02, 0.07, jointPx));
      vec3 d = tilt + tng * side * bevel * 0.55;
      normal = normalize(normal + mat3(viewMatrix) * d);
    }
  }`,
  // soft limestone: fine grain, faint veins, warm-grey grime collecting low and in crevices; terrace joints
  // with a little moss creeping into the lower courses
  fragmentFinal: /* glsl */ `
  {
    vec3 wp = vCWorldPos * uStoneScale;
    float jointPx = max(length(dFdx(vCWorldPos)), length(dFdy(vCWorldPos)));
    float grain = snoise(wp * 9.0) * 0.5 + 0.5;
    float mott = snoise(wp * 1.3 + 7.0) * 0.5 + 0.5;
    float vein = 1.0 - smoothstep(0.0, 0.035, abs(snoise(wp * vec3(0.9, 0.35, 0.9) + 3.0)));
    float m = (0.93 + 0.1 * grain) * (0.92 + 0.12 * mott) * (1.0 - 0.07 * vein);
    float side; vec3 tng;
    vec4 b = stoneBlock(vCWorldPos, side, tng);
    if (b.w > 0.5) {
      float j = (1.0 - smoothstep(0.006, 0.028 + jointPx * 0.7, b.x)) * (1.0 - smoothstep(0.02, 0.08, jointPx));
      m *= (0.93 + 0.1 * sHash(vec2(b.y, b.z))) * (1.0 - 0.38 * j);
      float moss = j * smoothstep(1.5, 5.0, b.z) * (0.5 + 0.5 * snoise(vCWorldPos * 0.9));
      gl_FragColor.rgb = mix(gl_FragColor.rgb, gl_FragColor.rgb * vec3(0.62, 0.7, 0.45), clamp(moss, 0.0, 1.0));
    }
    gl_FragColor.rgb *= m;
  }`,
});

export const Sanctuary: React.FC<SanctuaryProps> = ({
  center = [0, 0, 0],
  radius = 14,
  steps = 5,
  stepHeight = 0.32,
  columns = 12,
  columnHeight = 7.6,
  broken: brokenProp = { 2: 0.45, 7: 0.7, 9: 0.3 },
  gateAngle = -Math.PI / 2,
  gateRadius = 5.4,
  openAngle = Math.PI / 2,
  stoneColors: stoneColorsProp = ["#F2EAD8", "#D9CBB0", "#B9AD94"],
  goldColor = "#D6AE5C",
  orb = true,
  seed = 3,
}) => {
  const broken = useStable(brokenProp);
  const stoneColors = useStable(stoneColorsProp);
  const { atmo, time } = useCelestial();
  const [cx, cy, cz] = center;
  const topY = steps * stepHeight;
  const tread = 1.05;
  const platformR = radius - steps * tread;
  const colR = platformR - 1.4;

  const stone = useMemo(() => {
    const c0 = new THREE.Color(stoneColors[0]);
    const c1 = new THREE.Color(stoneColors[1]);
    const c2 = new THREE.Color(stoneColors[2]);
    const parts: THREE.BufferGeometry[] = [];
    const n = createNoise(seed);
    const rnd = mulberry32(seed * 17 + 1);

    // terraces: one chamfered stair profile, lathed
    const prof: Pt[] = [[0, topY]];
    const ao: number[] = [1];
    const ch = 0.05;
    for (let i = 0; i < steps; i++) {
      const r = platformR + i * tread;
      const y = topY - i * stepHeight;
      prof.push([r - ch, y], [r, y - ch], [r, y - stepHeight + 0.02], [r + 0.02, y - stepHeight]);
      ao.push(1, 1.04, 0.95, 0.72);
    }
    prof.push([radius, 0], [radius + 0.2, -0.6]);
    ao.push(0.7, 0.6);
    // LatheGeometry faces outward/up only when the profile runs bottom → top: reverse the stair list
    parts.push(latheAO(prof.slice().reverse(), ao.slice().reverse(), 192, c1));

    // columns: plinth, base moulding, fluted shaft with entasis, flared capital, abacus
    const colGeos: THREE.BufferGeometry[] = [];
    for (let i = 0; i < columns; i++) {
      const a = (i / columns) * Math.PI * 2 + Math.PI / columns;
      // leave the gate side open
      const da = Math.atan2(Math.sin(a - gateAngle), Math.cos(a - gateAngle));
      const dOpen = Math.atan2(Math.sin(a - openAngle), Math.cos(a - openAngle));
      if (Math.abs(da) < 0.42 || Math.abs(dOpen) < 0.55) continue;
      const H = columnHeight;
      const brk = broken[i];
      const hMax = brk ? H * brk : H;
      const p: Pt[] = [];
      const o: number[] = [];
      const push = (r: number, y: number, k: number) => {
        if (y <= hMax + 1e-4) {
          p.push([r, y]);
          o.push(k);
        }
      };
      push(0, 0, 0.6);
      push(0.66, 0, 0.62);
      push(0.66, 0.32, 0.85);
      push(0.6, 0.36, 1);
      push(0.56, 0.46, 0.95);
      push(0.5, 0.52, 0.9);
      const S = 14;
      for (let k = 0; k <= S; k++) {
        const u = k / S;
        const y = 0.6 + u * (H - 1.25);
        const r = 0.44 - 0.09 * u + 0.025 * Math.sin(u * Math.PI); // entasis
        push(r, y, 0.95 + 0.05 * u);
      }
      push(0.4, H - 0.6, 1);
      push(0.5, H - 0.4, 1);
      push(0.6, H - 0.22, 1.02);
      push(0.66, H - 0.2, 1);
      push(0.66, H, 1);
      push(0, H, 1);
      if (brk) {
        p.push([0.3, hMax + 0.05], [0, hMax + 0.12]);
        o.push(0.95, 0.9);
      }
      const g = latheAO(p, o, 72, c0);
      // flutes on the shaft + chipped weathering, jagged break
      const pos = g.attributes.position as THREE.BufferAttribute;
      const v = new THREE.Vector3();
      for (let k = 0; k < pos.count; k++) {
        v.fromBufferAttribute(pos, k);
        const r = Math.hypot(v.x, v.z);
        const th = Math.atan2(v.z, v.x);
        let f = 1;
        if (v.y > 0.62 && v.y < H - 0.62 && r > 0.2) f -= 0.045 * (0.5 + 0.5 * Math.cos(th * 18));
        f += 0.02 * n.fbm3(v.x * 3 + i * 7, v.y * 3, v.z * 3, 2);
        let y = v.y;
        if (brk && v.y > hMax - 0.6) y += (n.noise2(th * 2.5 + i, i * 3.1) * 0.5 + 0.2) * 0.7 * THREE.MathUtils.smoothstep(v.y, hMax - 0.6, hMax);
        pos.setXYZ(k, v.x * f, y, v.z * f);
      }
      g.computeVertexNormals();
      g.translate(Math.cos(a) * colR, topY, Math.sin(a) * colR);
      colGeos.push(g);
      // fallen drum segments near broken columns
      if (brk) {
        for (let d = 0; d < 2; d++) {
          const len = 0.9 + rnd() * 0.6;
          const drum = latheAO(
            [[0, 0], [0.4, 0], [0.38, len], [0, len]],
            [0.8, 0.85, 0.95, 0.9],
            40,
            c0,
          );
          drum.rotateZ(Math.PI / 2);
          drum.rotateY(rnd() * Math.PI);
          // rest on the platform just outside the colonnade (never mid-air over a step edge)
          const rr = Math.min(colR + 0.9 + rnd() * 0.5, platformR - 0.5);
          const aa = a + (rnd() - 0.5) * 0.5;
          drum.translate(Math.cos(aa) * rr + len * 0.5 * Math.cos(aa + 1.2), topY + 0.4, Math.sin(aa) * rr + len * 0.5 * Math.sin(aa + 1.2));
          colGeos.push(drum);
        }
      }
    }
    parts.push(...colGeos);

    // arc lintels over runs of intact columns
    const intact: number[] = [];
    for (let i = 0; i < columns; i++) {
      const a = (i / columns) * Math.PI * 2 + Math.PI / columns;
      const da = Math.atan2(Math.sin(a - gateAngle), Math.cos(a - gateAngle));
      const dOpen = Math.atan2(Math.sin(a - openAngle), Math.cos(a - openAngle));
      if (Math.abs(da) >= 0.42 && Math.abs(dOpen) >= 0.55 && !broken[i]) intact.push(i);
    }
    intact.forEach((i) => {
      if (!intact.includes((i + 1) % columns)) return;
      const a0 = (i / columns) * Math.PI * 2 + Math.PI / columns;
      const span = (Math.PI * 2) / columns;
      const L = latheAO(
        [
          [colR - 0.55, columnHeight],
          [colR + 0.55, columnHeight],
          [colR + 0.6, columnHeight + 0.12],
          [colR + 0.6, columnHeight + 0.62],
          [colR - 0.6, columnHeight + 0.62],
          [colR - 0.6, columnHeight + 0.12],
          [colR - 0.55, columnHeight],
        ],
        [0.8, 0.8, 0.95, 1, 1, 0.9, 0.8],
        16,
        c0,
        // LatheGeometry measures phi from +z toward +x; convert from the xz angle convention
        Math.PI / 2 - a0 - span - 0.06,
        span + 0.12,
      );
      L.translate(0, topY, 0);
      parts.push(L);
    });

    // ring gate on a stepped base
    const gate = ringSweep(gateRadius, 0.95, 0.8, 0.12, 160, c0);
    gate.rotateY(-gateAngle + Math.PI / 2);
    const gx = Math.cos(gateAngle) * (platformR - 1.0);
    const gz = Math.sin(gateAngle) * (platformR - 1.0);
    gate.translate(gx, topY + gateRadius - 0.35, gz);
    parts.push(gate);
    const plinth = new THREE.BoxGeometry(3.2, 0.5, 1.6);
    plinth.deleteAttribute("uv");
    const pc = new Float32Array((plinth.attributes.position as THREE.BufferAttribute).count * 3);
    for (let k = 0; k < pc.length / 3; k++) pc.set([c2.r, c2.g, c2.b], k * 3);
    plinth.setAttribute("color", new THREE.BufferAttribute(pc, 3));
    plinth.rotateY(-gateAngle + Math.PI / 2);
    plinth.translate(gx, topY + 0.25, gz);
    parts.push(plinth);

    // central pedestal under the orb
    parts.push(
      latheAO(
        [[0, 0], [0.9, 0], [0.9, 0.18], [0.55, 0.3], [0.42, 1.05], [0.62, 1.18], [0.62, 1.3], [0, 1.3]],
        [0.7, 0.72, 0.9, 0.95, 1, 1, 1, 1],
        64,
        c0,
      ).translate(0, topY, 0),
    );
    const merged = mergeGeometries(parts.map((g) => (g.index ? g.toNonIndexed() : g)));
    merged.computeVertexNormals();
    return merged;
  }, [stoneColors, seed, steps, stepHeight, radius, platformR, topY, columns, columnHeight, broken, colR, gateAngle, gateRadius, openAngle]);

  const gold = useMemo(() => {
    const parts: THREE.BufferGeometry[] = [];
    // inner inlay of the ring gate
    const inlay = new THREE.TorusGeometry(gateRadius - 0.5, 0.06, 10, 200);
    inlay.rotateY(-gateAngle + Math.PI / 2);
    inlay.translate(Math.cos(gateAngle) * (platformR - 1.0), topY + gateRadius - 0.35, Math.sin(gateAngle) * (platformR - 1.0));
    parts.push(inlay);
    // inlaid ring around the platform edge and the pedestal
    const edge = new THREE.TorusGeometry(platformR - 0.35, 0.035, 6, 220);
    edge.rotateX(Math.PI / 2);
    edge.translate(0, topY + 0.01, 0);
    parts.push(edge);
    const ped = new THREE.TorusGeometry(0.63, 0.04, 8, 64);
    ped.rotateX(Math.PI / 2);
    ped.translate(0, topY + 1.24, 0);
    parts.push(ped);
    return mergeGeometries(parts.map((g) => g.toNonIndexed()));
  }, [gateRadius, gateAngle, platformR, topY]);

  const stoneMat = useMemo(
    () =>
      patchCelestialMaterial(new THREE.MeshLambertMaterial({ vertexColors: true }), atmo, {
        rim: 0.7,
        key: "ivory-stone",
        hooks: stoneHooks(1, { center: [cx, cy, cz], topY, platformR, tread, stepHeight }),
      }),
    [atmo, cx, cy, cz, topY, platformR, stepHeight],
  );
  const goldMat = useMemo(
    () => patchCelestialMaterial(new THREE.MeshLambertMaterial({ color: goldColor, emissive: new THREE.Color(goldColor).multiplyScalar(0.18) }), atmo, { rim: 1.2, key: "gold" }),
    [atmo, goldColor],
  );
  const orbMat = useMemo(() => new THREE.MeshBasicMaterial({ color: new THREE.Color("#FFE2A0").multiplyScalar(5) }), []);
  const haloMat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { uColor: { value: new THREE.Color("#FFC872") } },
        vertexShader: `varying vec2 vUv; void main(){ vUv = uv; vec4 c = modelViewMatrix * vec4(0.0,0.0,0.0,1.0); c.xy += position.xy; gl_Position = projectionMatrix * c; }`,
        fragmentShader: `uniform vec3 uColor; varying vec2 vUv; void main(){ float r = length(vUv - 0.5) * 2.0; float a = pow(max(1.0 - r, 0.0), 2.6); gl_FragColor = vec4(uColor * a * 1.4, 1.0); }`,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    [],
  );
  const halo = useMemo(() => new THREE.PlaneGeometry(6, 6), []);
  const orbY = topY + 3.3 + Math.sin(time * 1.1) * 0.08;

  return (
    <group position={[cx, cy, cz]}>
      <mesh geometry={stone} material={stoneMat} castShadow receiveShadow />
      <mesh geometry={gold} material={goldMat} />
      {orb && (
        <>
          <mesh position={[0, orbY, 0]} material={orbMat}>
            <sphereGeometry args={[0.42, 32, 16]} />
          </mesh>
          <mesh position={[0, orbY, 0]} geometry={halo} material={haloMat} renderOrder={8} />
        </>
      )}
    </group>
  );
};

/** Height of the walkable surface of a terrace ring at distance r from the sanctuary centre. */
export const sanctuaryFloorY = (r: number, p: { radius?: number; steps?: number; stepHeight?: number } = {}) => {
  const radius = p.radius ?? 14;
  const steps = p.steps ?? 5;
  const sh = p.stepHeight ?? 0.32;
  const tread = 1.05;
  const platformR = radius - steps * tread;
  if (r <= platformR) return steps * sh;
  const i = Math.ceil((r - platformR) / tread);
  return Math.max(0, (steps - i) * sh);
};
