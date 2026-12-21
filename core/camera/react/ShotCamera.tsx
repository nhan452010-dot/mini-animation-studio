/**
 * Remotion + React Three Fiber binding: drives the R3F default camera from a
 * CameraShot at the current Remotion frame. Must be rendered inside <ThreeCanvas>.
 *
 * The camera is updated in a layout effect keyed on the frame, which runs before
 * @remotion/three draws the frame, so every rendered frame uses the exact state.
 */
import { useLayoutEffect } from 'react';
import { useThree } from '@react-three/fiber';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import type { PerspectiveCamera } from 'three';
import type { CameraShot, CameraState } from '../types';
import { applyCameraState } from '../adapter';

export interface ShotCameraProps {
  shot: CameraShot;
  /** Frame offset into the shot (e.g. when the shot starts later in a sequence). */
  from?: number;
  /** Called with the evaluated state each frame (for HUDs or DOF effects). */
  onState?: (state: CameraState) => void;
}

export const ShotCamera: React.FC<ShotCameraProps> = ({ shot, from = 0, onState }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const camera = useThree((s) => s.camera) as PerspectiveCamera;
  useLayoutEffect(() => {
    const state = shot.evaluate(frame - from, fps);
    applyCameraState(camera, state, width / height);
    onState?.(state);
  }, [camera, frame, fps, from, height, onState, shot, width]);
  return null;
};

/** Evaluates a shot at the current frame (for overlays rendered outside the canvas). */
export const useShotState = (shot: CameraShot, from = 0): CameraState => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return shot.evaluate(frame - from, fps);
};
