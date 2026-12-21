/**
 * Lens and focus utilities: FOV <-> focal length, rack focus, depth of field.
 * The default sensor height is 24 mm (the short side of a full-frame sensor).
 * Pass another sensor size when matching a specific camera.
 */
import { type EasingFn, Easing } from '../animation/easing';
import { progress } from '../animation/time';
import { DEG2RAD, RAD2DEG } from '../animation/math/scalar';

export const DEFAULT_SENSOR_MM = 24;

/** Vertical FOV (degrees) from focal length (mm) for a given sensor height (mm). */
export const focalLengthToFov = (focalLengthMm: number, sensorMm = DEFAULT_SENSOR_MM): number =>
  2 * Math.atan(sensorMm / (2 * focalLengthMm)) * RAD2DEG;

/** Focal length (mm) from vertical FOV (degrees). */
export const fovToFocalLength = (fovDeg: number, sensorMm = DEFAULT_SENSOR_MM): number =>
  sensorMm / (2 * Math.tan((fovDeg * DEG2RAD) / 2));

/**
 * Rack focus between two distances. Interpolates in diopters (1/distance), which
 * matches how a focus ring moves and avoids a rushed-then-slow feel.
 */
export const rackFocus = (
  frame: number,
  start: number,
  duration: number,
  fromDistance: number,
  toDistance: number,
  easing: EasingFn = Easing.sine.inOut,
): number => {
  const t = progress(frame, start, duration, { easing });
  const a = 1 / Math.max(1e-6, fromDistance);
  const b = 1 / Math.max(1e-6, toDistance);
  return 1 / (a + (b - a) * t);
};

/** Circle-of-confusion limit (mm) commonly used for a full-frame sensor. */
export const DEFAULT_COC_MM = 0.03;

/** Hyperfocal distance in meters. */
export const hyperfocalDistance = (focalLengthMm: number, fStop: number, cocMm = DEFAULT_COC_MM): number =>
  (focalLengthMm * focalLengthMm / (fStop * cocMm) + focalLengthMm) / 1000;

/** Near and far limits of acceptable sharpness (meters). far = Infinity beyond hyperfocal. */
export const depthOfField = (
  focalLengthMm: number,
  fStop: number,
  focusDistanceM: number,
  cocMm = DEFAULT_COC_MM,
): { near: number; far: number } => {
  const H = hyperfocalDistance(focalLengthMm, fStop, cocMm);
  const f = focalLengthMm / 1000;
  const s = focusDistanceM;
  const near = (s * (H - f)) / (H + s - 2 * f);
  const far = s >= H ? Infinity : (s * (H - f)) / (H - s);
  return { near, far };
};

/** Diameter of the blur circle (mm, on sensor) for an object at `objectDistanceM`. */
export const circleOfConfusion = (
  focalLengthMm: number,
  fStop: number,
  focusDistanceM: number,
  objectDistanceM: number,
): number => {
  const f = focalLengthMm;
  const s = focusDistanceM * 1000;
  const d = objectDistanceM * 1000;
  const A = f / fStop;
  return Math.abs((A * f * (d - s)) / (d * (s - f)));
};

/**
 * Vertical field of view that keeps an object of `height` at `distance` filling the same
 * frame height, the basis of the dolly-zoom ("vertigo") effect.
 */
export const fovForFraming = (height: number, distance: number): number =>
  2 * Math.atan(height / (2 * Math.max(1e-6, distance))) * RAD2DEG;
