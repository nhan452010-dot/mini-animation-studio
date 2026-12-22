import React, { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { limbGeometry, seedStarShapes, taperedTube } from "./geometry";
import { MANTLE_INNER, MANTLE_OUTER, createMantleGeometry, deformMantle, mantleCentreFrame } from "./mantle";
import { LUMI_LEG } from "./locomotion";
import { Pose } from "./poses";

export type LumiPalette = {
  hood: string;
  lining: string;
  tunic: string;
  sash: string;
  petalBase: string;
  petalTip: string;
  leggings: string;
  boots: string;
  skin: string;
  eyes: string;
  emblem: string;
  emblemIntensity: number;
  petalGlow: number;
};

export const LUMI_PALETTES: Record<"dawn" | "astral" | "sanctuary" | "crimson", LumiPalette> = {
  dawn: { hood: "#2F3F78", lining: "#F1E7D3", tunic: "#F1E7D3", sash: "#D9963F", petalBase: "#C46F32", petalTip: "#FFCF85", leggings: "#4A5276", boots: "#7A5640", skin: "#EFD8C4", eyes: "#1E2240", emblem: "#FFE6A8", emblemIntensity: 4, petalGlow: 0.35 },
  astral: { hood: "#3A2F6E", lining: "#E3E1F2", tunic: "#E7E4F0", sash: "#8C7FC4", petalBase: "#6F86D0", petalTip: "#DCE6FF", leggings: "#262A4A", boots: "#4A3F5E", skin: "#EAD6C8", eyes: "#14162E", emblem: "#CFF4FF", emblemIntensity: 6, petalGlow: 0.9 },
  sanctuary: { hood: "#E6D8BC", lining: "#FBF6EA", tunic: "#F7F1E3", sash: "#C89B4A", petalBase: "#D6AE5C", petalTip: "#FFF0C8", leggings: "#6F6A7E", boots: "#8A6A4A", skin: "#EFD8C4", eyes: "#2A2A40", emblem: "#FFE9B0", emblemIntensity: 3.5, petalGlow: 0.3 },
  crimson: { hood: "#4A2448", lining: "#F3E2D0", tunic: "#F0E0CC", sash: "#E07A3C", petalBase: "#D9573F", petalTip: "#FFC27A", leggings: "#2C1A3E", boots: "#5A3A2E", skin: "#EBD0BC", eyes: "#1E1426", emblem: "#FFD9A0", emblemIntensity: 5, petalGlow: 0.6 },
};

export type LumiProps = {
  pose: Pose;
  position?: [number, number, number];
  yaw?: number;
  scale?: number;
  palette?: keyof typeof LUMI_PALETTES | LumiPalette;
  time?: number;
  wind?: number;
  emblemGlow?: number;
  showMote?: boolean;
  castShadow?: boolean;
  /** 0 = no atmosphere (studio sheets), 1 = full world fog/rim. */
  atmosphere?: number;
};

// --- proportions (metres). Total height ≈ 1.0 m (hood tip excluded), ≈ 3.3 heads. ---
const HIP_Y = 0.37;
const THIGH = LUMI_LEG.thigh;
const SHIN = LUMI_LEG.shin;
const UPPER_ARM = 0.14;
const FOREARM = 0.125;
const SPINE_Y = 0.1; // waist above hips
const NECK_Y = 0.235; // neck base above waist
const HEAD_Y = 0.12; // head centre above neck base
const HOOD_R = 0.142;


const useLumiMaterials = (pal: LumiPalette, atmosphere: number) => {
  const { atmo } = useCelestial();
  return useMemo(() => {
    const opts = (rim: number, key: string) => ({ rim: rim * atmosphere * 1.6, fog: atmosphere, key });
    const cloth = (color: string, sheenColor: string, rough = 0.85) =>
      patchCelestialMaterial(new THREE.MeshPhysicalMaterial({ color, roughness: rough, sheen: 0.6, sheenRoughness: 0.55, sheenColor: new THREE.Color(sheenColor) }), atmo, opts(1, "lumi-cloth"));
    const petalTipGlow = { value: pal.petalGlow };
    const petal = patchCelestialMaterial(
      new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.75, sheen: 0.25, sheenColor: new THREE.Color(pal.petalTip), side: THREE.DoubleSide }),
      atmo,
      {
        rim: 1.3 * atmosphere,
        fog: atmosphere,
        key: "lumi-petal",
        hooks: {
          uniforms: { uTipGlow: petalTipGlow, uTipColor: { value: new THREE.Color(pal.petalTip) } },
          vertexHead: "varying float vPV;",
          beginVertex: "vPV = uv.y;",
          fragmentHead: "varying float vPV; uniform float uTipGlow; uniform vec3 uTipColor;",
          fragmentFinal: "gl_FragColor.rgb += uTipColor * uTipGlow * smoothstep(0.55, 1.0, vPV);",
        },
      },
    );
    return {
      hood: cloth(pal.hood, "#8ea0d8", 0.8),
      lining: patchCelestialMaterial(new THREE.MeshPhysicalMaterial({ color: pal.lining, roughness: 0.9, sheen: 0.4, sheenColor: new THREE.Color("#ffffff"), side: THREE.BackSide }), atmo, opts(0.4, "lumi-lining")),
      rim: cloth(pal.lining, "#ffffff", 0.9),
      tunic: cloth(pal.tunic, "#fff6e6", 0.88),
      // the skirt is open at the hem: draw its inside too, or lifted poses show only a floating hem line
      skirt: Object.assign(cloth(pal.tunic, "#fff6e6", 0.88), { side: THREE.DoubleSide }),
      sash: cloth(pal.sash, "#ffd9a0", 0.75),
      leggings: cloth(pal.leggings, "#7d86b8", 0.9),
      boots: patchCelestialMaterial(new THREE.MeshStandardMaterial({ color: pal.boots, roughness: 0.75 }), atmo, opts(0.8, "lumi-boots")),
      skin: patchCelestialMaterial(new THREE.MeshStandardMaterial({ color: pal.skin, roughness: 0.62 }), atmo, opts(0.6, "lumi-skin")),
      eyes: new THREE.MeshStandardMaterial({ color: pal.eyes, roughness: 0.25 }),
      catchlight: new THREE.MeshBasicMaterial({ color: new THREE.Color("#ffffff").multiplyScalar(1.6) }),
      emblem: new THREE.MeshBasicMaterial({ color: new THREE.Color(pal.emblem).multiplyScalar(pal.emblemIntensity), side: THREE.DoubleSide }),
      emblemSoft: new THREE.MeshBasicMaterial({ color: new THREE.Color(pal.emblem).multiplyScalar(pal.emblemIntensity * 0.35), side: THREE.DoubleSide }),
      mote: new THREE.MeshBasicMaterial({ color: new THREE.Color(pal.emblem).multiplyScalar(9) }),
      petal,
      petalTipGlow,
    };
  }, [atmo, pal, atmosphere]);
};

const useLumiGeometry = (pal: LumiPalette) =>
  useMemo(() => {
    // Hood shell: sphere stretched toward the crescent tail, with a front opening for the face.
    const tailDir = new THREE.Vector3(0, 0.35, -1).normalize();
    const A = 0.78;
    const B = 0.64;
    const b0 = -0.1;
    const inOpening = (d: THREE.Vector3) => {
      const a = Math.atan2(d.x, d.z);
      const b = Math.asin(THREE.MathUtils.clamp(d.y, -1, 1));
      return (a / A) ** 2 + ((b - b0) / B) ** 2 < 1;
    };
    // soft gathers where the cloth is drawn back into the tail
    const u = new THREE.Vector3(1, 0, 0);
    const v = new THREE.Vector3().crossVectors(tailDir, u);
    const gather = (d: THREE.Vector3) => {
      const c = d.dot(tailDir);
      const mask = THREE.MathUtils.smoothstep(c, -0.15, 0.55) * (1 - THREE.MathUtils.smoothstep(c, 0.86, 0.98));
      return 1 + 0.02 * mask * Math.sin(Math.atan2(d.dot(v), d.dot(u)) * 9 + c * 2.5);
    };
    const W = 144;
    const H = 96;
    const pos: number[] = [];
    const dirs: THREE.Vector3[] = [];
    for (let j = 0; j <= H; j++) {
      const th = (j / H) * Math.PI;
      for (let i = 0; i <= W; i++) {
        const ph = (i / W) * Math.PI * 2;
        const d = new THREE.Vector3(Math.sin(th) * Math.sin(ph), Math.cos(th), Math.sin(th) * Math.cos(ph));
        dirs.push(d);
        const k = Math.pow(Math.max(0, d.dot(tailDir)), 3);
        const r = HOOD_R * (1 + 0.28 * k) * gather(d);
        pos.push(d.x * r, d.y * r + 0.012, d.z * r - 0.01);
      }
    }
    const idx: number[] = [];
    for (let j = 0; j < H; j++) {
      for (let i = 0; i < W; i++) {
        const a = j * (W + 1) + i;
        const b = a + W + 1;
        const tri = [
          [a, b, a + 1],
          [b, b + 1, a + 1],
        ];
        for (const t of tri) {
          const allIn = t.every((v) => inOpening(dirs[v]));
          if (!allIn) idx.push(...t);
        }
      }
    }
    const shell = new THREE.BufferGeometry();
    shell.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    shell.setIndex(idx);
    shell.computeVertexNormals();
    const lining = shell.clone();
    lining.scale(0.965, 0.965, 0.965);
    // rim around the face opening
    const rimPts: THREE.Vector3[] = [];
    for (let s = 0; s < 64; s++) {
      const t = (s / 64) * Math.PI * 2;
      const a = A * Math.cos(t);
      const b = b0 + B * Math.sin(t);
      const d = new THREE.Vector3(Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b));
      const k = Math.pow(Math.max(0, d.dot(tailDir)), 3);
      const r = HOOD_R * (1 + 0.28 * k) * 0.99;
      rimPts.push(new THREE.Vector3(d.x * r, d.y * r + 0.012, d.z * r - 0.01));
    }
    const rim = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(rimPts, true), 128, 0.0125, 10, true);

    // the whole face sits inside the hood opening, so the closed hood wraps under the chin
    const face = new THREE.SphereGeometry(1, 48, 32);
    face.scale(0.1, 0.096, 0.082);
    face.translate(0, -0.008, 0.027);
    const eye = new THREE.SphereGeometry(1, 20, 14);
    const catchlight = new THREE.SphereGeometry(0.0042, 10, 8);

    // Bodice (spine-local, waist at y=0) and skirt (hips-local).
    const bodiceProfile = [
      [0.0, -0.02], [0.102, -0.02], [0.108, 0.05], [0.116, 0.12], [0.112, 0.17], [0.095, 0.2], [0.06, 0.225], [0.04, 0.24], [0.0, 0.245],
    ].map(([r, y]) => new THREE.Vector2(r, y));
    const bodice = new THREE.LatheGeometry(bodiceProfile, 40);
    bodice.scale(1, 1, 0.8);
    const skirtProfile = [
      [0.188, -0.196], [0.2, -0.19], [0.198, -0.178], [0.178, -0.13], [0.155, -0.07], [0.13, 0.0], [0.112, 0.06], [0.104, 0.12],
    ].map(([r, y]) => new THREE.Vector2(r, y));
    const skirt = new THREE.LatheGeometry(skirtProfile, 56);
    skirt.scale(1, 1, 0.86);
    const sash = new THREE.TorusGeometry(0.108, 0.016, 10, 48);
    sash.rotateX(Math.PI / 2);
    sash.scale(1, 1, 0.82);
    // hooded mantle: joins the hood to the shoulders like a short cloak
    // lathe profiles must run bottom → top so faces point outward
    // [y, half-width over the shoulders, half-depth]: wide enough to cover the arm joints, narrow front to back
    const capeRows: [number, number, number][] = [
      [0.104, 0.166, 0.129], [0.11, 0.174, 0.135], [0.13, 0.174, 0.129], [0.15, 0.171, 0.119], [0.17, 0.165, 0.108],
      [0.19, 0.154, 0.097], [0.208, 0.137, 0.087], [0.225, 0.115, 0.077], [0.242, 0.09, 0.067], [0.262, 0.066, 0.055], [0.265, 0.0, 0.0],
    ];
    const CAPE_SEG = 72;
    const mantle = new THREE.LatheGeometry(capeRows.map(([y, w]) => new THREE.Vector2(w, y)), CAPE_SEG);
    const capePos = mantle.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < capePos.count; i++) {
      const [, w, d] = capeRows[i % capeRows.length];
      if (w > 0) capePos.setZ(i, (capePos.getZ(i) * d) / w);
    }
    mantle.computeVertexNormals();
    const collar = new THREE.TorusGeometry(0.07, 0.018, 10, 32);
    collar.rotateX(Math.PI / 2);
    collar.scale(1, 1, 0.85);

    const upperArm = limbGeometry(UPPER_ARM, 0.037, 0.031);
    const forearm = limbGeometry(FOREARM, 0.031, 0.026);
    const cuff = new THREE.TorusGeometry(0.028, 0.009, 8, 20);
    cuff.rotateX(Math.PI / 2);
    // simplified hand: palm, softly curled fingers as one shape, and a thumb toward the front
    const palm = new THREE.SphereGeometry(1, 20, 14);
    palm.scale(0.021, 0.026, 0.024);
    const fingers = new THREE.SphereGeometry(1, 20, 14);
    fingers.scale(0.015, 0.027, 0.021);
    fingers.rotateX(-0.18);
    fingers.translate(0, -0.028, 0.002);
    const thumb = new THREE.CapsuleGeometry(0.0075, 0.02, 6, 12);
    thumb.rotateX(-0.62);
    thumb.translate(0, -0.012, 0.026);
    const hand = mergeGeometries([palm, fingers, thumb])!;
    const thigh = limbGeometry(THIGH, 0.046, 0.037);
    const shin = limbGeometry(SHIN, 0.037, 0.03);
    const boot = new THREE.SphereGeometry(1, 24, 16);
    boot.scale(0.046, 0.046, 0.075);
    boot.translate(0, -0.03, 0.022);
    const bootCuff = new THREE.TorusGeometry(0.036, 0.012, 8, 20);
    bootCuff.rotateX(Math.PI / 2);

    const [ring, star] = seedStarShapes(0.062);
    const emblemRing = new THREE.ShapeGeometry(ring, 24);
    const emblemStar = new THREE.ShapeGeometry(star, 8);
    const [ring2, star2] = seedStarShapes(0.09);
    const backRing = new THREE.ShapeGeometry(ring2, 24);
    const backStar = new THREE.ShapeGeometry(star2, 8);
    const mote = new THREE.SphereGeometry(0.018, 16, 12);
    return { shell, lining, rim, face, eye, catchlight, bodice, skirt, sash, collar, mantle, upperArm, forearm, cuff, hand, thigh, shin, boot, bootCuff, emblemRing, emblemStar, backRing, backStar, mote };
  }, [pal]);

/** Hood tail: crescent curl that streams back with `lift` and sways with `sway`. */
const tailGeometry = (lift: number, sway: number) => {
  const L = THREE.MathUtils.clamp(lift, -0.5, 1.2);
  const rest = [
    [0, 0.06, -0.08], [0, 0.085, -0.17], [0, 0.1, -0.26], [0, 0.135, -0.33], [0, 0.185, -0.335], [0, 0.205, -0.29],
  ];
  const stream = [
    [0, 0.06, -0.08], [0, 0.08, -0.18], [0, 0.095, -0.29], [0, 0.115, -0.4], [0, 0.14, -0.48], [0, 0.165, -0.51],
  ];
  const pts = rest.map((r, i) => {
    const s = stream[i];
    const t = Math.max(0, L);
    const droop = Math.min(0, L);
    const w = i / (rest.length - 1);
    return new THREE.Vector3(
      sway * 0.07 * w * w,
      THREE.MathUtils.lerp(r[1], s[1], t) + droop * 0.06 * w,
      THREE.MathUtils.lerp(r[2], s[2], t),
    );
  });
  const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
  return taperedTube(curve, (t) => 0.08 * Math.pow(1 - t, 1.15) + 0.004, 48, 16, [1, 0.8]);
};

const smooth = (a: number, b: number, x: number) => {
  const t = THREE.MathUtils.clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};

/**
 * Sitting drape (hips-local): the front of the tunic lies over the thighs and falls past the knees, the back
 * rests on the seat and pools outward. Returns the sitting position of a rest-pose skirt vertex.
 */
const SIT_THIGH_TOP = 0.03;
const SIT_KNEE_Z = 0.19;
const SIT_SEAT_Y = -0.07;
const sitDrape = (b: THREE.Vector3, out: THREE.Vector3) => {
  const ang = Math.atan2(b.x, b.z);
  const c = Math.cos(ang);
  const L = 0.06 - b.y; // cloth length below the hip line
  // front: down to the thigh tops, then forward along the thighs, then down past the knees
  let fy = Math.max(SIT_THIGH_TOP, 0.06 - L);
  let fz = b.z + Math.max(0, L - 0.03) * Math.max(0, c);
  if (fz > SIT_KNEE_Z) {
    // roll over the knees on a small arc, then fall almost straight down
    const over = fz - SIT_KNEE_Z;
    const r = 0.035;
    const arc = (Math.PI / 2) * r;
    if (over < arc) {
      const phi = over / r;
      fz = SIT_KNEE_Z + r * Math.sin(phi);
      fy = SIT_THIGH_TOP - r * (1 - Math.cos(phi));
    } else {
      const rest = over - arc;
      fz = SIT_KNEE_Z + r + rest * 0.2 + Math.sin(ang * 11) * 0.006 * Math.min(1, rest / 0.04);
      fy = SIT_THIGH_TOP - r - rest * 0.98;
    }
  }
  const fx = b.x * 1.12;
  // the cloth sags into the gap between the thighs
  const gap = Math.max(0, 1 - (fx / 0.075) ** 2);
  fy -= 0.03 * gap * smooth(0.05, 0.14, fz);
  // back: rests on the seat, the extra length pools outward
  const by = Math.max(SIT_SEAT_Y + 0.004, b.y);
  const excess = Math.max(0, SIT_SEAT_Y - b.y);
  const grow = 1 + excess * 3.2;
  const wF = smooth(-0.25, 0.55, c);
  out.set(THREE.MathUtils.lerp(b.x * grow, fx, wF), THREE.MathUtils.lerp(by, fy, wF), THREE.MathUtils.lerp(b.z * grow, fz, wF));
  return out;
};

const CAPE_CLEARANCE = 0.044;

/** Drapes the capelet over the shoulders: cloth inside an upper-arm capsule is pushed out to its surface. */
const capeDeform = (base: Float32Array, out: THREE.BufferAttribute, pose: Pose) => {
  const arms = ([1, -1] as const).map((side) => {
    const from = new THREE.Vector3(0.112 * side, 0.185, -0.005);
    const dir = new THREE.Vector3(0, -1, 0).applyEuler(new THREE.Euler(...(side === 1 ? pose.shoulderL : pose.shoulderR)));
    return { from, dir };
  });
  const v = new THREE.Vector3();
  const axis = new THREE.Vector3();
  for (let i = 0; i < base.length / 3; i++) {
    v.fromArray(base, i * 3);
    for (const { from, dir } of arms) {
      const t = THREE.MathUtils.clamp(axis.subVectors(v, from).dot(dir), 0, UPPER_ARM);
      axis.copy(from).addScaledVector(dir, t);
      const d = v.distanceTo(axis);
      if (d < CAPE_CLEARANCE && d > 1e-5) v.sub(axis).multiplyScalar(CAPE_CLEARANCE / d).add(axis);
    }
    out.setXYZ(i, v.x, v.y, v.z);
  }
  out.needsUpdate = true;
};

const skirtDeform = (base: Float32Array, out: THREE.BufferAttribute, pose: Pose, time: number, wind: number, noise: ReturnType<typeof createNoise>) => {
  const n = base.length / 3;
  const v = new THREE.Vector3();
  const b = new THREE.Vector3();
  const sp = new THREE.Vector3();
  // 0 standing/walking … 1 both thighs forward (sitting): blends in the seated drape
  const sit = THREE.MathUtils.clamp((Math.min(Math.max(0, -pose.thighL[0]), Math.max(0, -pose.thighR[0])) - 0.8) / 0.5, 0, 1);
  for (let i = 0; i < n; i++) {
    v.set(base[i * 3], base[i * 3 + 1], base[i * 3 + 2]);
    b.copy(v);
    const below = THREE.MathUtils.clamp((0.06 - v.y) / 0.25, 0, 1); // 0 at hip, 1 at hem
    if (below > 0) {
      const ang = Math.atan2(v.x, v.z); // 0 = front
      // thighs push the skirt: forward swing lifts the front, backward swing lifts the back
      const legs: [number, number][] = [
        [pose.thighL[0], 0.55],
        [pose.thighR[0], -0.55],
      ];
      let rot = 0;
      for (const [th, legAng] of legs) {
        const fwd = Math.max(0, -th);
        const back = Math.max(0, th);
        const dFront = Math.abs(Math.atan2(Math.sin(ang - legAng * 0.6), Math.cos(ang - legAng * 0.6)));
        const dBack = Math.abs(Math.atan2(Math.sin(ang - Math.PI), Math.cos(ang - Math.PI)));
        // the skirt has room for a walking stride: the thigh only drags it a little until it reaches the cloth
        rot -= (fwd * 0.3 + Math.max(0, fwd - 0.45) * 0.95) * Math.exp(-(dFront * dFront) / 0.9);
        rot += back * Math.exp(-(dBack * dBack) / 1.4) * 0.6;
      }
      const flutter = noise.noise3(Math.cos(ang) * 1.5, Math.sin(ang) * 1.5, time * 0.9) * 0.05 * (0.3 + wind);
      const r = rot * below;
      const y = v.y - 0.0;
      const z = v.z;
      v.y = y * Math.cos(r) - z * Math.sin(r);
      v.z = y * Math.sin(r) + z * Math.cos(r);
      const rad = Math.hypot(v.x, v.z);
      const grow = 1 + flutter * below;
      v.x *= grow;
      v.z *= grow;
      v.y += flutter * below * 0.4 * rad;
      if (sit > 0) v.lerp(sitDrape(b, sp), sit);
    }
    out.setXYZ(i, v.x, v.y, v.z);
  }
  out.needsUpdate = true;
};

/** LUMI — CELESTIAL's silent celestial explorer (procedural model + rig). */
export const Lumi: React.FC<LumiProps> = ({
  pose,
  position = [0, 0, 0],
  yaw = 0,
  scale = 1,
  palette = "dawn",
  time = 0,
  wind = 0.3,
  emblemGlow = 1,
  showMote = false,
  castShadow = true,
  atmosphere = 1,
}) => {
  const pal = typeof palette === "string" ? LUMI_PALETTES[palette] : palette;
  const mats = useLumiMaterials(pal, atmosphere);
  const geo = useLumiGeometry(pal);
  const noise = useMemo(() => createNoise(77), []);
  const tail = useMemo(() => tailGeometry(pose.tail[0], pose.tail[1] + Math.sin(time * 1.4) * 0.15 * wind), [pose.tail, time, wind]);
  const skirtGeo = useMemo(() => geo.skirt.clone(), [geo]);
  const skirtBase = useMemo(() => new Float32Array((geo.skirt.attributes.position as THREE.BufferAttribute).array), [geo]);
  const capeGeo = useMemo(() => geo.mantle.clone(), [geo]);
  const capeBase = useMemo(() => new Float32Array((geo.mantle.attributes.position as THREE.BufferAttribute).array), [geo]);
  const mantleOuter = useMemo(() => createMantleGeometry(MANTLE_OUTER, pal.petalBase, pal.petalTip), [pal.petalBase, pal.petalTip]);
  const mantleInner = useMemo(() => createMantleGeometry(MANTLE_INNER, pal.petalBase, pal.petalTip), [pal.petalBase, pal.petalTip]);
  const root = useRef<THREE.Group>(null);

  useLayoutEffect(() => {
    skirtDeform(skirtBase, skirtGeo.attributes.position as THREE.BufferAttribute, pose, time, wind, noise);
    skirtGeo.computeVertexNormals();
    capeDeform(capeBase, capeGeo.attributes.position as THREE.BufferAttribute, pose);
    capeGeo.computeVertexNormals();
    deformMantle(mantleOuter, MANTLE_OUTER, pose, time, wind);
    deformMantle(mantleInner, MANTLE_INNER, pose, time, wind);
  });
  useLayoutEffect(() => () => {
    mantleOuter.dispose();
    mantleInner.dispose();
  }, [mantleOuter, mantleInner]);
  useLayoutEffect(() => {
    root.current?.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh) {
        m.castShadow = castShadow && m.material !== mats.emblem && m.material !== mats.mote;
        m.receiveShadow = true;
      }
    });
  });
  useLayoutEffect(() => () => tail.dispose(), [tail]);

  const blink = pose.eyes;
  const emblemFrame = mantleCentreFrame(MANTLE_OUTER, 0.57, pose, time, wind);

  const renderArm = (side: 1 | -1) => {
    const sh = side === 1 ? pose.shoulderL : pose.shoulderR;
    const el = side === 1 ? pose.elbowL : pose.elbowR;
    const wr = side === 1 ? pose.wristL : pose.wristR;
    return (
      <group key={`arm${side}`} position={[0.112 * side, 0.185, -0.005]} rotation={sh}>
        <mesh geometry={geo.upperArm} material={mats.tunic} />
        <group position={[0, -UPPER_ARM, 0]} rotation={[el, 0, 0]}>
          <mesh geometry={geo.forearm} material={mats.tunic} />
          <mesh geometry={geo.cuff} material={mats.sash} position={[0, -FOREARM + 0.012, 0]} />
          <group position={[0, -FOREARM, 0]} rotation={wr}>
            <mesh geometry={geo.hand} material={mats.skin} position={[0, -0.03, 0.004]} />
          </group>
        </group>
      </group>
    );
  };

  const renderLeg = (side: 1 | -1) => {
    const th = side === 1 ? pose.thighL : pose.thighR;
    const kn = side === 1 ? pose.kneeL : pose.kneeR;
    const an = side === 1 ? pose.ankleL : pose.ankleR;
    return (
      <group key={`leg${side}`} position={[0.058 * side, -0.02, 0]} rotation={th}>
        <mesh geometry={geo.thigh} material={mats.leggings} />
        <group position={[0, -THIGH, 0]} rotation={[kn, 0, 0]}>
          <mesh geometry={geo.shin} material={mats.leggings} />
          <group position={[0, -SHIN, 0]} rotation={[an, 0, 0]}>
            <mesh geometry={geo.bootCuff} material={mats.boots} position={[0, 0.018, 0]} />
            <mesh geometry={geo.boot} material={mats.boots} />
          </group>
        </group>
      </group>
    );
  };

  return (
    <group ref={root} position={position} rotation={[0, yaw, 0]} scale={scale}>
      {/* body pivot near the centre of mass so flight poses rotate naturally */}
      <group position={[0, 0.62, 0]} rotation={[pose.rootPitch, 0, pose.rootRoll]}>
        <group position={[0, -0.62 + HIP_Y + pose.rootY, 0]} rotation={pose.hips}>
          <mesh geometry={skirtGeo} material={mats.skirt} />
          {renderLeg(1)}
          {renderLeg(-1)}
          <group position={[0, SPINE_Y, 0]} rotation={pose.spine}>
            <mesh geometry={geo.bodice} material={mats.tunic} />
            <mesh geometry={geo.sash} material={mats.sash} position={[0, 0.0, 0]} />
            <mesh geometry={capeGeo} material={mats.hood} />
            {/* Seed Star pendant */}
            <group position={[0, 0.142, 0.132]} rotation={[-0.42, 0, 0]} scale={1.15}>
              <mesh geometry={geo.emblemRing} material={mats.emblem} scale={emblemGlow > 0 ? 1 : 0} />
              <mesh geometry={geo.emblemStar} material={mats.emblem} position={[0, 0, 0.001]} />
            </group>
            {/* Petal mantle: one scalloped cloth surface over an offset inner layer */}
            <mesh geometry={mantleInner} material={mats.petal} />
            <mesh geometry={mantleOuter} material={mats.petal} />
            <group position={emblemFrame.attach} rotation={[0, Math.PI, 0]}>
              <group rotation={[-emblemFrame.tilt, 0, 0]}>
                <group position={[0, -emblemFrame.along, emblemFrame.normal]}>
                  <mesh geometry={geo.backRing} material={mats.emblemSoft} />
                  <mesh geometry={geo.backStar} material={mats.emblemSoft} position={[0, 0, 0.001]} />
                </group>
              </group>
            </group>
            {renderArm(1)}
            {renderArm(-1)}
            <group position={[0, NECK_Y, 0]} rotation={pose.neck}>
              <group position={[0, HEAD_Y, 0]} rotation={pose.head}>
                <mesh geometry={geo.face} material={mats.skin} />
                {[1, -1].map((s) => (
                  <group key={s} position={[0.038 * s, -0.004, 0.104]} rotation={[0, 0.3 * s, 0]}>
                    <mesh geometry={geo.eye} material={mats.eyes} scale={[0.0145, 0.021 * Math.max(0.08, blink), 0.006]} />
                    {blink > 0.4 && <mesh geometry={geo.catchlight} material={mats.catchlight} position={[0.004 * s, 0.007, 0.005]} />}
                  </group>
                ))}
                <mesh geometry={geo.shell} material={mats.hood} />
                <mesh geometry={geo.lining} material={mats.lining} />
                <mesh geometry={geo.rim} material={mats.rim} />
                <mesh geometry={tail} material={mats.hood} />
              </group>
            </group>
          </group>
        </group>
      </group>
      {showMote && (
        <group position={[Math.cos(time * 1.1) * 0.42, 1.12 + Math.sin(time * 2.3) * 0.06, Math.sin(time * 1.1) * 0.42]}>
          <mesh geometry={geo.mote} material={mats.mote} />
        </group>
      )}
    </group>
  );
};
