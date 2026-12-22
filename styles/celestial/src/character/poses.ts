import { walkLegs } from "./locomotion";

/**
 * LUMI pose library. Angles in radians, joint-local Euler XYZ.
 * Conventions (character faces +Z):
 *  - limbs hang along -Y; rotation X < 0 swings a limb forward, X > 0 backward
 *  - shoulder Z: left arm outward = +Z, right arm outward = -Z
 *  - spine/neck/head X > 0 bends forward (look down), X < 0 arches back (look up)
 *  - knee X > 0 bends the shin backward; elbow X < 0 bends the forearm forward
 */
export type V3 = [number, number, number];

export type Pose = {
  rootY: number;
  rootPitch: number;
  rootRoll: number;
  hips: V3;
  spine: V3;
  neck: V3;
  head: V3;
  shoulderL: V3;
  shoulderR: V3;
  elbowL: number;
  elbowR: number;
  wristL: V3;
  wristR: V3;
  thighL: V3;
  thighR: V3;
  kneeL: number;
  kneeR: number;
  ankleL: number;
  ankleR: number;
  /** 0 = petals hang, 1 = fully spread into a glide fan. */
  petalSpread: number;
  /** Extra backward lift of the petals (wind / speed). */
  petalLift: number;
  /** Hood tail: [lift, sideSway]. */
  tail: [number, number];
  eyes: number;
};

export const NEUTRAL: Pose = {
  rootY: 0,
  rootPitch: 0,
  rootRoll: 0,
  hips: [0, 0, 0],
  spine: [0, 0, 0],
  neck: [0, 0, 0],
  head: [0, 0, 0],
  shoulderL: [0, 0, 0.12],
  shoulderR: [0, 0, -0.12],
  elbowL: -0.15,
  elbowR: -0.15,
  wristL: [0, 0, 0],
  wristR: [0, 0, 0],
  thighL: [0, 0, 0.03],
  thighR: [0, 0, -0.03],
  kneeL: 0.04,
  kneeR: 0.04,
  ankleL: 0,
  ankleR: 0,
  petalSpread: 0,
  petalLift: 0,
  tail: [0, 0],
  eyes: 1,
};

const p = (o: Partial<Pose>): Pose => ({ ...NEUTRAL, ...o });

export const POSES: Record<string, Pose> = {
  idle: p({ spine: [0.03, 0, 0], head: [0.05, 0.12, 0.04], shoulderL: [0.05, 0, 0.14], shoulderR: [-0.03, 0, -0.16], elbowL: -0.25, elbowR: -0.18, thighL: [0.02, 0, 0.06], thighR: [-0.02, 0, -0.02] }),
  turnToLight: p({ spine: [-0.04, 0.18, 0], neck: [-0.08, 0.35, 0], head: [-0.18, 0.55, 0.05], shoulderL: [0.05, 0, 0.16], shoulderR: [-0.05, 0, -0.14], elbowL: -0.3, elbowR: -0.2, petalLift: 0.12, tail: [0.12, 0.25] }),
  lookUp: p({ spine: [-0.12, 0, 0], neck: [-0.25, 0, 0], head: [-0.45, 0.05, 0], shoulderL: [0.15, 0, 0.18], shoulderR: [0.15, 0, -0.18], elbowL: -0.2, elbowR: -0.2, petalLift: 0.1, tail: [0.15, 0] }),
  discover: p({
    rootY: -0.13, hips: [0.25, 0, 0], spine: [0.35, 0, 0], neck: [0.15, 0, 0], head: [0.3, -0.15, 0.08],
    shoulderL: [-0.9, 0, 0.1], elbowL: -0.7, wristL: [0, 0, 0], shoulderR: [-0.4, 0, -0.15], elbowR: -1.1,
    thighL: [-0.55, 0, 0.05], kneeL: 1.1, ankleL: -0.3, thighR: [0.05, 0, -0.08], kneeR: 0.95, ankleR: -0.25, petalSpread: 0.08,
  }),
  sit: p({
    rootY: -0.3, hips: [0, 0, 0], spine: [0.12, 0, 0], head: [0.1, 0.1, 0],
    shoulderL: [-0.2, 0, 0.25], elbowL: -0.5, shoulderR: [-0.2, 0, -0.25], elbowR: -0.5,
    thighL: [-1.5, 0, 0.12], kneeL: 1.45, ankleL: -0.1, thighR: [-1.5, 0, -0.12], kneeR: 1.45, ankleR: -0.1,
  }),
  reach: p({
    spine: [-0.15, 0, -0.05], neck: [-0.2, 0, 0], head: [-0.5, 0, -0.05],
    shoulderL: [-2.85, 0, 0.1], elbowL: -0.1, wristL: [-0.2, 0, 0], shoulderR: [-0.1, 0, -0.35], elbowR: -0.2,
    thighL: [0.1, 0, 0.02], kneeL: 0.0, ankleL: 0.45, thighR: [-0.05, 0, -0.04], kneeR: 0.1, ankleR: 0.3, petalLift: 0.15, tail: [0.2, 0],
  }),
  fly: p({
    rootPitch: 1.25, spine: [-0.15, 0, 0], neck: [-0.55, 0, 0], head: [-0.55, 0, 0],
    shoulderL: [0.35, 0, 0.35], elbowL: -0.1, shoulderR: [0.35, 0, -0.35], elbowR: -0.1,
    thighL: [0.12, 0, 0.06], kneeL: 0.35, ankleL: 0.6, thighR: [0.18, 0, -0.06], kneeR: 0.55, ankleR: 0.6,
    petalSpread: 0.55, petalLift: 0.8, tail: [0.9, 0],
  }),
  glide: p({
    rootPitch: 0.95, spine: [-0.1, 0, 0], neck: [-0.4, 0, 0], head: [-0.45, 0, 0],
    shoulderL: [0.05, 0, 1.35], elbowL: -0.05, wristL: [0, 0, 0.1], shoulderR: [0.05, 0, -1.35], elbowR: -0.05, wristR: [0, 0, -0.1],
    thighL: [0.15, 0, 0.12], kneeL: 0.25, ankleL: 0.5, thighR: [0.15, 0, -0.12], kneeR: 0.3, ankleR: 0.5,
    petalSpread: 1, petalLift: 0.4, tail: [0.75, 0],
  }),
  land: p({
    rootY: -0.12, hips: [0.2, 0, 0], spine: [0.3, 0, 0], head: [-0.15, 0, 0],
    shoulderL: [-0.35, 0, 0.9], elbowL: -0.35, shoulderR: [-0.35, 0, -0.9], elbowR: -0.35,
    thighL: [-0.75, 0, 0.12], kneeL: 1.2, ankleL: -0.35, thighR: [-0.2, 0, -0.12], kneeR: 0.9, ankleR: -0.4,
    petalSpread: 0.45, petalLift: -0.15, tail: [-0.25, 0],
  }),
};

/**
 * Foot-locked walk cycle. phase in [0,1) = two steps, left foot striking at phase 0. Move the character by
 * walkCycleLength(stride) per cycle (locomotion.ts) and the planted boot stays fixed on the ground.
 */
export const walkPose = (phase: number, stride = 1): Pose => {
  const legs = walkLegs(phase, stride);
  // arms, chest and tail counter-swing: +1 when the left foot is furthest forward (phase 0)
  const c = Math.cos(phase * Math.PI * 2);
  const bob = Math.cos(phase * Math.PI * 4);
  return p({
    rootY: legs.rootY,
    hips: [0, -c * 0.05 * stride, 0],
    spine: [0.07 + bob * 0.012, c * 0.09 * stride, 0],
    neck: [-0.02, -c * 0.03 * stride, 0],
    head: [-0.02 - bob * 0.012, 0, 0],
    thighL: [legs.left.thigh, 0, 0.03],
    thighR: [legs.right.thigh, 0, -0.03],
    kneeL: legs.left.knee,
    kneeR: legs.right.knee,
    ankleL: legs.left.ankle,
    ankleR: legs.right.ankle,
    shoulderL: [c * 0.42 * stride, 0, 0.12],
    shoulderR: [-c * 0.42 * stride, 0, -0.12],
    elbowL: -0.28 - Math.max(0, -c) * 0.3,
    elbowR: -0.28 - Math.max(0, c) * 0.3,
    petalLift: 0.14 + bob * 0.03,
    tail: [0.12 - bob * 0.03, -Math.cos(phase * Math.PI * 2 - 0.6) * 0.12],
  });
};

/** Run cycle: forward lean, larger amplitudes, flight phase. */
export const runPose = (phase: number): Pose => {
  const a = phase * Math.PI * 2;
  const s = Math.sin(a);
  return p({
    rootY: 0.01 + Math.abs(Math.sin(a)) * 0.05,
    hips: [0.18, s * 0.12, 0],
    spine: [0.22, -s * 0.1, 0],
    neck: [-0.1, 0, 0],
    head: [-0.12, s * 0.05, 0],
    thighL: [-s * 0.85 - 0.15, 0, 0.04],
    thighR: [s * 0.85 - 0.15, 0, -0.04],
    kneeL: 0.3 + Math.max(0, Math.sin(a + 1.1)) * 1.3,
    kneeR: 0.3 + Math.max(0, Math.sin(a + 1.1 + Math.PI)) * 1.3,
    ankleL: Math.sin(a - 0.5) * 0.35,
    ankleR: Math.sin(a - 0.5 + Math.PI) * 0.35,
    shoulderL: [s * 0.85, 0, 0.18],
    shoulderR: [-s * 0.85, 0, -0.18],
    elbowL: -1.2,
    elbowR: -1.2,
    petalSpread: 0.15,
    petalLift: 0.55,
    tail: [0.55, -s * 0.15],
  });
};

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const lerp3 = (a: V3, b: V3, t: number): V3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

/** Blend two poses (t in [0,1], already eased). */
export const blendPose = (a: Pose, b: Pose, t: number): Pose => {
  const out = { ...a } as Pose;
  (Object.keys(a) as (keyof Pose)[]).forEach((k) => {
    const va = a[k] as unknown;
    const vb = b[k] as unknown;
    if (typeof va === "number") (out as Record<string, unknown>)[k] = lerp(va, vb as number, t);
    else if (Array.isArray(va) && va.length === 3) (out as Record<string, unknown>)[k] = lerp3(va as V3, vb as V3, t);
    else if (Array.isArray(va) && va.length === 2) (out as Record<string, unknown>)[k] = [lerp(va[0], (vb as number[])[0], t), lerp(va[1], (vb as number[])[1], t)];
  });
  return out;
};
