import * as THREE from "three";

type Vec3 = [number, number, number];

const smoothstep = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export type CloudPassTiming = {
  /** Frame at which the first wisps enter, the frame is fully covered, starts to open, and is clear again. */
  enter: number;
  full: number;
  open: number;
  clear: number;
};

/** Frame to switch scenes on: the middle of the fully covered interval. */
export const cloudPassCut = (t: CloudPassTiming) => Math.round((t.full + t.open) / 2);

/** Veil state for a frame of a cloud pass. `travel` always increases, so the flight never reverses. */
export const cloudPassState = (frame: number, t: CloudPassTiming) => ({
  cover: smoothstep(t.enter, t.full, frame) * (1 - smoothstep(t.open, t.clear, frame)),
  travel: (frame - t.enter) * 0.052,
  tone: smoothstep(t.full - 4, t.open + 10, frame),
  rise: smoothstep(t.full - 6, t.clear, frame) * 0.55,
});

/** Projects a world point to frame coordinates (0..1, y down) for a camera described by position and target. */
export const projectToFrame = (point: Vec3, cam: Vec3, target: Vec3, fov: number, aspect: number): { x: number; y: number } => {
  const camera = new THREE.PerspectiveCamera(fov, aspect, 0.1, 1e4);
  camera.position.set(...cam);
  camera.lookAt(new THREE.Vector3(...target));
  camera.updateMatrixWorld();
  camera.updateProjectionMatrix();
  const v = new THREE.Vector3(...point).project(camera);
  return { x: v.x * 0.5 + 0.5, y: 0.5 - v.y * 0.5 };
};
