import { cubicBezier } from "../../../core/animation/easing";
import { defineShot, orbit } from "../../../core/camera";
import { tokens } from "../../../styles/celestial/src/tokens";

// One four-second lens study, with a locked head and tail for the two scale matches.
const [x1, y1, x2, y2] = tokens.motion.easing.celestialInOut;
export const ease = cubicBezier(x1, y1, x2, y2);
export const hold = 12;
export const frames = 120;
export const landing: [number, number, number] = [0.05, 1.36, 0.06];
const move = orbit({
  name: "Into the leaf",
  durationInFrames: frames - 2 * hold,
  center: landing,
  radius: [5.95, 1.18],
  elevation: [-7, 8],
  azimuth: [-18, 17],
  easing: ease,
  fov: 34,
  lens: { near: 0.02, far: 4000 },
});
export const leafCamera = defineShot(move.name, { durationInFrames: frames }, (_, { frame, fps }) =>
  move.evaluate(frame - hold, fps),
);
