/**
 * Technical camera moves. Every move returns a CameraShot, a pure function of
 * (frame, fps). The defaults are neutral technical values, not artistic presets:
 * Style Packs define their own presets on top of these primitives.
 */
import { type EasingFn, Easing } from '../animation/easing';
import { DEG2RAD, lerp, clamp } from '../animation/math/scalar';
import { type Vec3, add3, sub3, scale3, lerp3, normalize3, fromSpherical, distance3, length3, cross3, dot3 } from '../animation/math/vec';
import { quatMultiply, quatFromAxisAngle, quatLookAt, quatSquad, quatSquadControl, quatAlignHemispheres, type Quat } from '../animation/math/quat';
import { type Path, createCatmullRomPath } from '../animation/path';
import { createNoise, fbm2 } from '../animation/noise';
import type { Seed } from '../animation/random';
import { type CameraShot, type CameraState, type Lens } from './types';
import { lookAtState, orientedState } from './lookat';
import { defineShot, type ShotTiming } from './shot';
import { fovForFraming } from './lens';

type Range = number | readonly [number, number];
const rangeAt = (r: Range, u: number): number => (typeof r === 'number' ? r : lerp(r[0], r[1], u));

interface MoveBase extends ShotTiming {
  name?: string;
  lens?: Partial<Lens>;
  /** Field of view over the shot (degrees). Overrides lens.fov. */
  fov?: Range;
}

const lensAt = (o: MoveBase, u: number): Partial<Lens> => (o.fov === undefined ? { ...o.lens } : { ...o.lens, fov: rangeAt(o.fov, u) });
const defaultEase = Easing.sine.inOut;

/** Rolls a camera state around its own view axis (degrees). */
export const applyRoll = (s: CameraState, rollDeg: number): CameraState =>
  rollDeg === 0 ? s : { ...s, quaternion: quatMultiply(s.quaternion, quatFromAxisAngle([0, 0, 1], rollDeg * DEG2RAD)) };

// ---------------------------------------------------------------------------

export interface StaticOptions extends MoveBase {
  position: Vec3;
  target: Vec3;
}

/** Locked-off camera. A legitimate static shot, not a failed animation. */
export const staticShot = (o: StaticOptions): CameraShot =>
  defineShot(o.name ?? 'static', o, (u) => lookAtState(o.position, o.target, lensAt(o, u)));

// ---------------------------------------------------------------------------

export interface DollyOptions extends MoveBase {
  from: Vec3;
  to: Vec3;
  /**
   * What the camera looks at. A point keeps the subject centered while the camera
   * travels; omitted = the camera looks along the travel direction (a pure push-in).
   */
  target?: Vec3 | readonly [Vec3, Vec3];
}

/** Dolly / truck / pedestal: straight-line travel between two positions. */
export const dolly = (o: DollyOptions): CameraShot => {
  const easing = o.easing ?? defaultEase;
  const dir = normalize3(sub3(o.to, o.from));
  return defineShot(o.name ?? 'dolly', { ...o, easing }, (u) => {
    const p = lerp3(o.from, o.to, u);
    let target: Vec3;
    if (!o.target) target = add3(p, length3(dir) > 0 ? dir : [0, 0, -1]);
    else if (Array.isArray(o.target[0])) {
      const [a, b] = o.target as readonly [Vec3, Vec3];
      target = lerp3(a, b, u);
    } else target = o.target as Vec3;
    const s = lookAtState(p, target, lensAt(o, u));
    return o.target ? s : { ...s, focusDistance: o.lens?.focusDistance ?? s.focusDistance };
  });
};

// ---------------------------------------------------------------------------

export interface OrbitOptions extends MoveBase {
  center: Vec3;
  radius: Range;
  /** Azimuth in degrees around +Y (0 = on +Z side of the center). */
  azimuth: Range;
  /** Elevation in degrees above the XZ plane. */
  elevation?: Range;
  /** Where to look (default the center). */
  target?: Vec3;
  /** Roll in degrees. */
  roll?: Range;
}

/** Orbit / arc around a center. Radius, azimuth and elevation can all animate. */
export const orbit = (o: OrbitOptions): CameraShot =>
  defineShot(o.name ?? 'orbit', { ...o, easing: o.easing ?? defaultEase }, (u) => {
    const p = add3(o.center, fromSpherical(rangeAt(o.radius, u), rangeAt(o.azimuth, u) * DEG2RAD, rangeAt(o.elevation ?? 15, u) * DEG2RAD));
    return applyRoll(lookAtState(p, o.target ?? o.center, lensAt(o, u)), o.roll === undefined ? 0 : rangeAt(o.roll, u));
  });

// ---------------------------------------------------------------------------

export interface CraneOptions extends MoveBase {
  /** Base of the crane column (on the ground). */
  base: Vec3;
  /** Height of the arm pivot above the base. */
  columnHeight?: number;
  /** Arm length from pivot to camera. */
  armLength: number;
  /** Arm angle in degrees above horizontal (animating it raises/lowers the camera). */
  boom: Range;
  /** Arm swing in degrees around the column (azimuth). */
  swing?: Range;
  /** Where the camera looks. If omitted, the camera keeps a fixed tilt given by `tilt`. */
  target?: Vec3;
  /** Tilt in degrees when no target is given (negative = looking down). */
  tilt?: Range;
}

/** Crane / jib: camera on the end of a pivoting arm. Produces the curved rise of a real jib. */
export const crane = (o: CraneOptions): CameraShot =>
  defineShot(o.name ?? 'crane', { ...o, easing: o.easing ?? defaultEase }, (u) => {
    const pivot = add3(o.base, [0, o.columnHeight ?? 1.5, 0]);
    const swing = rangeAt(o.swing ?? 0, u) * DEG2RAD;
    const boom = rangeAt(o.boom, u) * DEG2RAD;
    const p = add3(pivot, fromSpherical(o.armLength, swing, boom));
    if (o.target) return lookAtState(p, o.target, lensAt(o, u));
    // Look outward along the arm direction, tilted.
    const outward = normalize3([Math.sin(swing), 0, Math.cos(swing)]);
    const tilt = rangeAt(o.tilt ?? 0, u) * DEG2RAD;
    const look = add3(p, add3(scale3(outward, Math.cos(tilt)), [0, Math.sin(tilt), 0]));
    return { ...lookAtState(p, look, lensAt(o, u)), target: undefined };
  });

// ---------------------------------------------------------------------------

export interface FlyThroughOptions extends MoveBase {
  /** Control points (Catmull-Rom, centripetal) or a prebuilt Path. */
  path: readonly Vec3[] | Path;
  /** How far ahead (normalized arc length) the camera aims. Default 0.04. */
  lookAhead?: number;
  /** Optional fixed point to look at instead of looking ahead. */
  lookAt?: Vec3;
  /** Max bank (roll) in degrees into turns. 0 disables banking. */
  bank?: number;
  /** Turn rate (deg/s) that produces the full bank angle. Default 45. */
  bankAtTurnRate?: number;
}

/** Fly-through along a spline at constant speed (eased at the ends), optionally banking into turns. */
export const flyThrough = (o: FlyThroughOptions): CameraShot => {
  const path: Path = Array.isArray(o.path) ? createCatmullRomPath(o.path as Vec3[]) : (o.path as Path);
  const lookAhead = o.lookAhead ?? 0.04;
  const easing = o.easing ?? defaultEase;
  const aimAt = (u: number): Vec3 => {
    if (u + lookAhead <= 1 || path.closed) return path.pointAt(u + lookAhead);
    // Past the end: extrapolate along the end tangent.
    return add3(path.pointAt(1), scale3(path.tangentAt(1), (u + lookAhead - 1) * path.length));
  };
  const heading = (u: number): number => {
    const d = sub3(aimAt(u), path.pointAt(u));
    return Math.atan2(d[0], d[2]);
  };
  return defineShot(o.name ?? 'flyThrough', { ...o, easing }, (u, time) => {
    const p = path.pointAt(u);
    let s = lookAtState(p, o.lookAt ?? aimAt(u), lensAt(o, u));
    if (!o.lookAt) s = { ...s, focusDistance: o.lens?.focusDistance ?? s.focusDistance };
    if (o.bank) {
      // Heading change rate (rad/s) measured over +-1 frame of the eased move.
      const span = Math.max(1, o.durationInFrames - 1);
      const tA = Math.max(0, time.t - 1 / span), tB = Math.min(1, time.t + 1 / span);
      let dh = heading(easing(tB)) - heading(easing(tA));
      dh = Math.atan2(Math.sin(dh), Math.cos(dh));
      const turnRateDeg = tB > tA ? dh / (((tB - tA) * span) / time.fps) / DEG2RAD : 0;
      s = applyRoll(s, -clamp(turnRateDeg / (o.bankAtTurnRate ?? 45), -1, 1) * o.bank);
    }
    return s;
  });
};

// ---------------------------------------------------------------------------

export interface TrackingOptions extends MoveBase {
  /** Subject position as a function of time in seconds. */
  subject: (seconds: number) => Vec3;
  /** Camera offset from the subject (world space). */
  offset: Vec3;
  /** Offset follows the subject's heading (side/chase cams). Default false (world-space offset). */
  relativeToHeading?: boolean;
  /** Camera position lag (seconds, exponential smoothing). Default 0.35. */
  lag?: number;
  /** Aim lag (seconds). Default 0.1. */
  aimLag?: number;
  /** Offset added to the aim point (e.g. look slightly ahead / above). */
  aimOffset?: Vec3;
}

const smoothSubject = (subject: (s: number) => Vec3, seconds: number, fps: number, tau: number): Vec3 => {
  if (tau <= 0) return subject(seconds);
  const n = Math.ceil(tau * 5 * fps);
  const alpha = 1 - Math.exp(-1 / (tau * fps));
  // Before the shot starts we assume the subject was where it is at t = 0 (no pre-roll jump).
  let y = subject(Math.max(0, seconds - n / fps));
  for (let i = n - 1; i >= 0; i--) {
    const s = subject(Math.max(0, seconds - i / fps));
    y = [y[0] + alpha * (s[0] - y[0]), y[1] + alpha * (s[1] - y[1]), y[2] + alpha * (s[2] - y[2])];
  }
  return y;
};

/** Tracking / follow camera with deterministic lag (evaluated over a fixed history window). */
export const tracking = (o: TrackingOptions): CameraShot =>
  defineShot(o.name ?? 'tracking', { ...o, easing: Easing.linear }, (u, { seconds, fps }) => {
    const lagged = smoothSubject(o.subject, seconds, fps, o.lag ?? 0.35);
    let offset = o.offset;
    if (o.relativeToHeading) {
      const ahead = o.subject(seconds + 0.05);
      const behind = o.subject(Math.max(0, seconds - 0.05));
      const fwd = normalize3([ahead[0] - behind[0], 0, ahead[2] - behind[2]]);
      if (length3(fwd) > 0) {
        const right = normalize3(cross3(fwd, [0, 1, 0]));
        offset = add3(add3(scale3(right, o.offset[0]), [0, o.offset[1], 0]), scale3(fwd, -o.offset[2]));
      }
    }
    const aim = add3(smoothSubject(o.subject, seconds, fps, o.aimLag ?? 0.1), o.aimOffset ?? [0, 0, 0]);
    return lookAtState(add3(lagged, offset), aim, lensAt(o, u));
  });

// ---------------------------------------------------------------------------

export interface FramingMoveOptions extends MoveBase {
  fromPosition: Vec3;
  toPosition: Vec3;
  fromTarget: Vec3;
  toTarget: Vec3;
  /** Lifts the camera path into an arc of this height at mid-move. */
  arcHeight?: number;
  /** Separate easing for the aim (target) so the reveal can "lead" or "lag" the move. */
  targetEasing?: EasingFn;
}

/** Interpolates both position and aim point, the building block of reveals and re-framings. */
export const framingMove = (o: FramingMoveOptions): CameraShot => {
  const easing = o.easing ?? defaultEase;
  return defineShot(o.name ?? 'framing', { ...o, easing: Easing.linear }, (t) => {
    const u = easing(t);
    const ut = (o.targetEasing ?? easing)(t);
    const arc = (o.arcHeight ?? 0) * Math.sin(Math.PI * u);
    const p = add3(lerp3(o.fromPosition, o.toPosition, u), [0, arc, 0]);
    return lookAtState(p, lerp3(o.fromTarget, o.toTarget, ut), lensAt(o, u));
  });
};

export interface RevealOptions extends MoveBase {
  /** What gets revealed. */
  subject: Vec3;
  /** Final camera position. */
  endPosition: Vec3;
  /**
   * Kind of technical reveal:
   *  - 'rise': starts low, aimed at the ground in front, rises to frame the subject
   *  - 'pullBack': starts close on a detail, pulls back to show the whole subject
   *  - 'pan': starts aimed away from the subject (sideways) and pans onto it
   */
  kind?: 'rise' | 'pullBack' | 'pan';
  /** Strength of the start offset (world units / degrees for pan). Default depends on kind. */
  amount?: number;
}

/** Reveal moves expressed as framing moves with neutral, technical defaults. */
export const reveal = (o: RevealOptions): CameraShot => {
  const kind = o.kind ?? 'rise';
  const toCam = sub3(o.endPosition, o.subject);
  const dist = length3(toCam);
  let fromPosition: Vec3, fromTarget: Vec3;
  const horizontal = normalize3([-toCam[0], 0, -toCam[2]]);
  if (kind === 'rise') {
    const a = o.amount ?? dist * 0.35;
    fromPosition = add3(o.endPosition, [0, -a, 0]);
    fromTarget = add3(fromPosition, add3(scale3(horizontal, dist * 0.5), [0, -dist * 0.35, 0]));
  } else if (kind === 'pullBack') {
    const a = o.amount ?? 0.75;
    fromPosition = lerp3(o.endPosition, o.subject, a);
    fromTarget = o.subject;
  } else {
    const deg = (o.amount ?? 50) * DEG2RAD;
    fromPosition = o.endPosition;
    const back = sub3(o.subject, o.endPosition);
    const rotated: Vec3 = [back[0] * Math.cos(deg) + back[2] * Math.sin(deg), back[1], -back[0] * Math.sin(deg) + back[2] * Math.cos(deg)];
    fromTarget = add3(o.endPosition, rotated);
  }
  return framingMove({
    ...o,
    name: o.name ?? `reveal-${kind}`,
    fromPosition,
    toPosition: o.endPosition,
    fromTarget,
    toTarget: o.subject,
    targetEasing: kind === 'pan' ? o.easing ?? defaultEase : Easing.cubic.inOut,
  });
};

// ---------------------------------------------------------------------------

export interface MacroOptions extends MoveBase {
  subject: Vec3;
  /** Camera distance range from the subject (small, e.g. [0.6, 0.25]). */
  distance: Range;
  /** Viewing direction as azimuth/elevation degrees. */
  azimuth?: Range;
  elevation?: Range;
  /** Micro drift amplitude in world units (simulates a slider/handheld macro rig). Default 1% of distance. */
  drift?: number;
  /** Drift frequency (Hz). Default 0.3. */
  driftFrequency?: number;
  seed?: Seed;
}

/**
 * Macro: very close, narrow field of view, focus locked to the subject with a
 * shallow depth of field (lens defaults fov 20, aperture 2), subtle deterministic drift.
 */
export const macro = (o: MacroOptions): CameraShot => {
  const noise = createNoise(o.seed ?? 'macro');
  return defineShot(o.name ?? 'macro', { ...o, easing: o.easing ?? defaultEase }, (u, { seconds }) => {
    const d = rangeAt(o.distance, u);
    const base = add3(o.subject, fromSpherical(d, rangeAt(o.azimuth ?? 0, u) * DEG2RAD, rangeAt(o.elevation ?? 10, u) * DEG2RAD));
    const amp = o.drift ?? d * 0.01;
    const f = o.driftFrequency ?? 0.3;
    const drift: Vec3 = [
      amp * fbm2(noise, seconds * f, 1.5, { octaves: 2 }),
      amp * fbm2(noise, seconds * f, 9.5, { octaves: 2 }),
      amp * fbm2(noise, seconds * f, 17.5, { octaves: 2 }),
    ];
    const p = add3(base, drift);
    const lens = { fov: 20, aperture: 2, near: Math.min(0.01, d * 0.05), ...lensAt(o, u) };
    return { ...lookAtState(p, o.subject, lens), focusDistance: distance3(p, o.subject) };
  });
};

// ---------------------------------------------------------------------------

export interface SplineCameraOptions extends MoveBase {
  /** Camera positions (Catmull-Rom control points). */
  positions: readonly Vec3[];
  /** Aim points: a single point, or a spline of points traversed in sync with the positions. */
  targets: Vec3 | readonly Vec3[];
  closed?: boolean;
  /** Catmull-Rom alpha (0.5 centripetal). */
  alpha?: number;
}

/** Position and aim both follow splines, parameterized by arc length (constant speed) then eased. */
export const splineCamera = (o: SplineCameraOptions): CameraShot => {
  const posPath = createCatmullRomPath(o.positions, { closed: o.closed, alpha: o.alpha });
  const multi = Array.isArray(o.targets[0]);
  const targetPath = multi ? createCatmullRomPath(o.targets as readonly Vec3[], { closed: o.closed, alpha: o.alpha }) : null;
  return defineShot(o.name ?? 'spline', { ...o, easing: o.easing ?? defaultEase }, (u) => {
    const p = posPath.pointAt(u);
    const target = targetPath ? targetPath.pointAt(u) : (o.targets as Vec3);
    return lookAtState(p, target, lensAt(o, u));
  });
};

// ---------------------------------------------------------------------------

export interface CameraKey {
  frame: number;
  position: Vec3;
  /** Aim point, or an explicit orientation. Use the same kind on every key. */
  target?: Vec3;
  quaternion?: Quat;
  fov?: number;
  focusDistance?: number;
}

export interface KeyframeCameraOptions {
  name?: string;
  keys: readonly CameraKey[];
  lens?: Partial<Lens>;
  /** Position interpolation: time-knotted Catmull-Rom through keys (default) or linear. */
  interpolation?: 'spline' | 'linear';
  /**
   * Easing applied to the whole key range (e.g. sine.inOut to start and end at rest).
   * Applied globally rather than per segment so the motion stays smooth through keys.
   */
  easing?: EasingFn;
}

/**
 * Catmull-Rom whose knots are the key times (Barry-Goldman form). Velocity is
 * continuous across keys even when keys are unevenly spaced in time.
 */
const timeKnottedSpline = (times: readonly number[], values: readonly Vec3[]) => {
  const n = values.length;
  const P = (i: number): Vec3 =>
    i < 0 ? sub3(scale3(values[0], 2), values[1]) : i >= n ? sub3(scale3(values[n - 1], 2), values[n - 2]) : values[i];
  const T = (i: number): number =>
    i < 0 ? 2 * times[0] - times[1] : i >= n ? 2 * times[n - 1] - times[n - 2] : times[i];
  return (seg: number, t: number): Vec3 => {
    const t0 = T(seg - 1), t1 = T(seg), t2 = T(seg + 1), t3 = T(seg + 2);
    const p0 = P(seg - 1), p1 = P(seg), p2 = P(seg + 1), p3 = P(seg + 2);
    const m = (a: Vec3, b: Vec3, ta: number, tb: number): Vec3 => lerp3(a, b, (t - ta) / (tb - ta));
    const a1 = m(p0, p1, t0, t1), a2 = m(p1, p2, t1, t2), a3 = m(p2, p3, t2, t3);
    return m(m(a1, a2, t0, t2), m(a2, a3, t1, t3), t1, t2);
  };
};

/**
 * Keyframed camera.
 *  - Positions pass through every key on a time-knotted Catmull-Rom spline (C1 in time).
 *  - Keys with targets: the aim point is splined the same way and the camera looks at it.
 *  - Keys with quaternions: orientation uses squad (spherical cubic), shortest arc, no gimbal lock.
 */
export const keyframeCamera = (o: KeyframeCameraOptions): CameraShot => {
  const keys = o.keys;
  if (keys.length < 2) throw new Error('keyframeCamera: need at least 2 keys');
  for (let i = 1; i < keys.length; i++) {
    if (!(keys[i].frame > keys[i - 1].frame)) throw new Error('keyframeCamera: key frames must be strictly increasing');
  }
  const useTargets = keys.every((k) => k.target);
  if (!useTargets && !keys.every((k) => k.quaternion || k.target)) throw new Error('keyframeCamera: each key needs a target or a quaternion');
  const times = keys.map((k) => k.frame);
  const posSpline = timeKnottedSpline(times, keys.map((k) => k.position));
  const targetSpline = useTargets ? timeKnottedSpline(times, keys.map((k) => k.target!)) : null;
  const quats = quatAlignHemispheres(keys.map((k) => k.quaternion ?? quatLookAt(k.position, k.target!)));
  const controls = quats.map((q, i) => quatSquadControl(quats[Math.max(0, i - 1)], q, quats[Math.min(quats.length - 1, i + 1)]));
  const first = times[0];
  const last = times[times.length - 1];
  const durationInFrames = last - first + 1;
  const easing = o.easing ?? Easing.linear;
  return {
    name: o.name ?? 'keyframes',
    durationInFrames,
    evaluate(frame) {
      const local = Math.min(Math.max(frame, 0), durationInFrames - 1);
      const f = first + easing(durationInFrames > 1 ? local / (durationInFrames - 1) : 1) * (last - first);
      let i = 0;
      while (i < keys.length - 2 && f >= keys[i + 1].frame) i++;
      const a = keys[i], b = keys[i + 1];
      const t = (f - a.frame) / (b.frame - a.frame);
      const linear = o.interpolation === 'linear';
      const position = linear ? lerp3(a.position, b.position, t) : posSpline(i, f);
      const lens: Partial<Lens> = { ...o.lens };
      const fovA = a.fov ?? o.lens?.fov, fovB = b.fov ?? o.lens?.fov;
      if (fovA !== undefined && fovB !== undefined) lens.fov = lerp(fovA, fovB, t);
      if (targetSpline) {
        const target = linear ? lerp3(a.target!, b.target!, t) : targetSpline(i, f);
        const s = lookAtState(position, target, lens);
        if (a.focusDistance !== undefined && b.focusDistance !== undefined) return { ...s, focusDistance: lerp(a.focusDistance, b.focusDistance, t) };
        return s;
      }
      const quaternion = quatSquad(quats[i], quats[i + 1], controls[i], controls[i + 1], t);
      const s = orientedState(position, quaternion, lens);
      if (a.focusDistance !== undefined && b.focusDistance !== undefined) return { ...s, focusDistance: lerp(a.focusDistance, b.focusDistance, t) };
      return s;
    },
  };
};

// ---------------------------------------------------------------------------

export interface DollyZoomOptions extends MoveBase {
  subject: Vec3;
  /** Direction from subject to camera (normalized internally). */
  direction: Vec3;
  /** Camera distance from the subject over the move. */
  distance: readonly [number, number];
  /** Height of the region kept constant in frame (world units). */
  frameHeight: number;
}

/** Dolly zoom ("vertigo"): the camera travels while the FOV compensates so the subject's size stays constant. */
export const dollyZoom = (o: DollyZoomOptions): CameraShot => {
  const dir = normalize3(o.direction);
  return defineShot(o.name ?? 'dollyZoom', { ...o, easing: o.easing ?? defaultEase }, (u) => {
    const d = lerp(o.distance[0], o.distance[1], u);
    const p = add3(o.subject, scale3(dir, d));
    return lookAtState(p, o.subject, { ...o.lens, fov: fovForFraming(o.frameHeight, d) });
  });
};
