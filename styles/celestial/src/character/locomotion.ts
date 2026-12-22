/**
 * Foot-locked walk for LUMI. Foot paths are authored in hip space and solved with two-bone IK, so the
 * planted boot moves backward at exactly the body's forward speed: no foot sliding at any stride or tempo.
 * Pure functions of phase; nothing is integrated over time.
 */
export const LUMI_LEG = {
  thigh: 0.155,
  shin: 0.15,
  /** Height of the hip joint above ground in the rest pose (rootY = 0). */
  hipHeight: 0.35,
  /** Ankle height above ground with the boot flat (rest pose, straight leg). */
  ankleHeight: 0.045,
} as const;

/** Fraction of the cycle each foot spends on the ground (> 0.5: a walk always has a foot down). */
const DUTY = 0.6;
/** Distance the planted foot sweeps back under the hip, in metres, at stride = 1. */
const SWEEP = 0.27;
const FOOT_LIFT = 0.055;

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
const ease = (x: number) => {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
};
const wrap01 = (x: number) => x - Math.floor(x);

/** Metres travelled per walk cycle (two steps). Forward speed = walkCycleLength(stride) / cycleSeconds. */
export const walkCycleLength = (stride = 1) => (SWEEP * stride) / DUTY;

export type FootTarget = { z: number; y: number; pitch: number; planted: boolean };

/** Foot path for one leg: ankle position relative to a point on the ground under the hip (z forward). */
export const walkFoot = (phase: number, stride = 1): FootTarget => {
  const u = wrap01(phase);
  const S = SWEEP * stride;
  if (u < DUTY) {
    const k = u / DUTY;
    // heel strike rolls flat early in the stance; the heel peels off at the end
    const strike = 1 - ease(k / 0.18);
    const peel = ease((k - 0.68) / 0.32);
    return { z: S * (0.5 - k), y: LUMI_LEG.ankleHeight + 0.006 * strike + 0.035 * peel, pitch: -0.28 * strike + 0.5 * peel, planted: true };
  }
  // swing: cubic Hermite whose end slopes equal the stance speed, so foot velocity is continuous
  const w = (u - DUTY) / (1 - DUTY);
  const m = (-S * (1 - DUTY)) / DUTY;
  const w2 = w * w;
  const w3 = w2 * w;
  const z = (2 * w3 - 3 * w2 + 1) * (-S / 2) + (w3 - 2 * w2 + w) * m + (-2 * w3 + 3 * w2) * (S / 2) + (w3 - w2) * m;
  const y = LUMI_LEG.ankleHeight + 0.035 * (1 - ease(w / 0.6)) + 0.006 * ease((w - 0.5) / 0.5) + FOOT_LIFT * Math.sin(Math.PI * w) ** 2;
  return { z, y, pitch: 0.5 * (1 - ease(w / 0.55)) - 0.28 * ease((w - 0.45) / 0.55), planted: false };
};

/** Pelvis offset (rootY): lowered enough that both legs reach, highest as the legs pass each other. */
export const walkRootY = (phase: number, stride = 1) => -0.03 * stride + 0.009 * stride * Math.cos((phase - DUTY / 2) * Math.PI * 4);

/** Two-bone IK in the sagittal plane. Returns joint rotations (X axis) in LUMI's pose conventions. */
export const solveLeg = (z: number, y: number, footPitch: number) => {
  const a = LUMI_LEG.thigh;
  const b = LUMI_LEG.shin;
  const d = Math.min((a + b) * 0.9995, Math.max(Math.abs(a - b) + 1e-3, Math.hypot(z, y)));
  const knee = Math.PI - Math.acos((a * a + b * b - d * d) / (2 * a * b));
  const thighForward = Math.atan2(z, -y) + Math.acos((a * a + d * d - b * b) / (2 * a * d));
  const thigh = -thighForward;
  return { thigh, knee, ankle: footPitch - thigh - knee };
};

/** Ankle position (z, y) relative to the hip joint, from joint rotations. Inverse check of solveLeg. */
export const ankleFromAngles = (thigh: number, knee: number) => ({
  z: -LUMI_LEG.thigh * Math.sin(thigh) - LUMI_LEG.shin * Math.sin(thigh + knee),
  y: -LUMI_LEG.thigh * Math.cos(thigh) - LUMI_LEG.shin * Math.cos(thigh + knee),
});

/** Joint angles of both legs and the pelvis height for a walk phase (left leg leads by half a cycle). */
export const walkLegs = (phase: number, stride = 1) => {
  const rootY = walkRootY(phase, stride);
  const hip = LUMI_LEG.hipHeight + rootY;
  const leg = (ph: number) => {
    const f = walkFoot(ph, stride);
    return solveLeg(f.z, f.y - hip, f.pitch);
  };
  return { rootY, left: leg(phase), right: leg(phase + 0.5) };
};
