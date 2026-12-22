import { useLayoutEffect } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";

export type Vec3 = [number, number, number];

export type CameraRigProps = {
  position: Vec3;
  target: Vec3;
  fov?: number;
  roll?: number; // degrees
  near?: number;
  far?: number;
};

/**
 * Places the default perspective camera deterministically for the current frame.
 * (Phase 01 utility; the style-independent camera system lives in core/camera.)
 */
export const CameraRig: React.FC<CameraRigProps> = ({ position, target, fov = 35, roll = 0, near = 0.05, far = 6000 }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  useLayoutEffect(() => {
    camera.position.set(...position);
    camera.up.set(0, 1, 0);
    camera.lookAt(new THREE.Vector3(...target));
    if (roll) camera.rotateZ(THREE.MathUtils.degToRad(roll));
    camera.fov = fov;
    camera.near = near;
    camera.far = far;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
  });
  return null;
};

/** Mixes two camera states; t should already be eased. */
export const mixVec3 = (a: Vec3, b: Vec3, t: number): Vec3 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
