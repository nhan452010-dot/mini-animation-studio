/**
 * Applies a CameraState to a Three.js-like perspective camera without importing
 * three (structural typing), so the pure camera library stays dependency-free.
 */
import type { CameraState } from './types';

export interface PerspectiveCameraLike {
  position: { set(x: number, y: number, z: number): unknown };
  quaternion: { set(x: number, y: number, z: number, w: number): unknown };
  fov: number;
  near: number;
  far: number;
  aspect?: number;
  focus?: number;
  updateProjectionMatrix(): void;
  updateMatrixWorld?(force?: boolean): void;
}

export const applyCameraState = (camera: PerspectiveCameraLike, s: CameraState, aspect?: number): void => {
  camera.position.set(s.position[0], s.position[1], s.position[2]);
  camera.quaternion.set(s.quaternion[0], s.quaternion[1], s.quaternion[2], s.quaternion[3]);
  camera.fov = s.fov;
  camera.near = s.near;
  camera.far = s.far;
  if (aspect !== undefined) camera.aspect = aspect;
  // Three's PerspectiveCamera.focus is used by StereoCamera and some DOF effects.
  if ('focus' in camera) camera.focus = s.focusDistance;
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld?.(true);
};
