/**
 * Neutral technical demonstration shots for the camera system. These are test
 * fixtures for validating motion, NOT artistic presets of any Style Pack.
 * Kept pure (no React/three) so they are also validated in unit tests.
 */
import type { Vec3 } from '../../animation/math/vec';
import { Easing } from '../../animation/easing';
import { createCatmullRomPath } from '../../animation/path';
import type { CameraShot } from '../types';
import { crane, dolly, dollyZoom, flyThrough, keyframeCamera, macro, orbit, reveal, tracking } from '../moves';
import { cameraSequence } from '../sequence';
import { withShake } from '../modifiers';

/** Wider demo lens so the test scene's references stay visible in a 9:16 frame. */
const DEMO_LENS = { fov: 55 };

export const SUBJECT: Vec3 = [0, 1, 0];

/** Pillars of the neutral test scene: [x, z, height]. */
export const PILLARS: readonly (readonly [number, number, number])[] = [
  [-8, -8, 4], [8, -8, 3], [-8, 8, 2.5], [8, 8, 5], [5.5, -12, 6], [-12, 0, 3], [14, 3, 3.5], [3.5, 12, 2],
  [-3, -20, 4], [4, -26, 5], [-5, -32, 3], [3, -42, 4], [-4, -48, 5],
];

/** Wall used by the reveal demo (center, size). */
export const REVEAL_WALL = { center: [0, 1, 6.5] as Vec3, size: [6, 2, 0.4] as Vec3 };

/** Path of the moving subject in the tracking demo (seconds -> position). */
const trackPath = createCatmullRomPath([[-10, 0.5, 6], [-4, 0.5, 0], [2, 0.5, 4], [8, 0.5, -2], [12, 0.5, -8]]);
export const TRACK_SECONDS = 5;
export const trackedSubject = (seconds: number): Vec3 =>
  trackPath.pointAt(Easing.sine.inOut(Math.min(1, Math.max(0, seconds / TRACK_SECONDS))));

export const FLY_PATH: Vec3[] = [[0, 2, 18], [2.5, 2.4, 8], [-2.5, 2.2, -3], [2, 3, -15], [-1, 3.2, -27], [0, 4, -38]];

/** Bounding boxes of the scene's solid objects, for clearance validation. */
export const SCENE_OBSTACLES = [
  ...PILLARS.map(([x, z, h], i) => ({ center: [x, h / 2, z] as const, size: [1, h, 1] as const, label: `pillar ${i}` })),
  { center: [SUBJECT[0], 0.25, SUBJECT[2]] as const, size: [1.8, 0.5, 1.8] as const, label: 'pedestal' },
  { center: SUBJECT, size: [1.2, 1.2, 1.2] as const, label: 'subject' },
  { center: [0, -0.5, 0] as const, size: [400, 1, 400] as const, label: 'ground' },
];

export interface DemoShot {
  id: string;
  title: string;
  description: string;
  shot: CameraShot;
}

const sequenceShot = cameraSequence(
  [
    { shot: orbit({ durationInFrames: 90, center: SUBJECT, radius: 9, azimuth: [-30, 20], elevation: [12, 18], lens: DEMO_LENS }) },
    { shot: dolly({ durationInFrames: 90, from: [7, 2.2, 5], to: [3, 1.6, 2], target: SUBJECT, lens: DEMO_LENS }), transition: { type: 'blend', durationInFrames: 30 } },
    {
      shot: withShake(crane({ durationInFrames: 90, base: [0, 0, 9], armLength: 3, boom: [0, 45], target: SUBJECT, lens: DEMO_LENS }), { seed: 3, position: 0.015, rotation: 0.25 }),
      transition: { type: 'cut' },
    },
  ],
  'sequence',
);

export const demoShots: DemoShot[] = [
  {
    id: 'Dolly',
    title: 'Dolly (push-in)',
    description: 'Straight-line travel, target held in frame, sine in/out acceleration.',
    shot: dolly({ durationInFrames: 90, from: [0, 1.8, 14], to: [0, 1.4, 4], target: SUBJECT , lens: DEMO_LENS }),
  },
  {
    id: 'Orbit',
    title: 'Orbit',
    description: '120° orbit with rising elevation around the subject.',
    shot: orbit({ durationInFrames: 150, center: SUBJECT, radius: 8, azimuth: [-60, 60], elevation: [8, 25] , lens: DEMO_LENS }),
  },
  {
    id: 'Crane',
    title: 'Crane / jib',
    description: 'Arm booms from -10° to 50° while swinging 30°, aimed at the subject.',
    shot: crane({ durationInFrames: 120, base: [0, 0, 8], columnHeight: 1.5, armLength: 4, boom: [-10, 50], swing: [-15, 15], target: SUBJECT , lens: DEMO_LENS }),
  },
  {
    id: 'FlyThrough',
    title: 'Fly-through',
    description: 'Centripetal spline between pillars, look-ahead aim, banking into turns.',
    shot: flyThrough({ durationInFrames: 180, path: FLY_PATH, bank: 12, lookAhead: 0.08, lens: DEMO_LENS }),
  },
  {
    id: 'Tracking',
    title: 'Tracking',
    description: 'Follows a moving subject with 0.4 s positional lag.',
    shot: tracking({ durationInFrames: 150, subject: trackedSubject, offset: [0, 3, 7], lag: 0.4, aimLag: 0.08 , lens: DEMO_LENS }),
  },
  {
    id: 'Reveal',
    title: 'Reveal (rise)',
    description: 'Starts low behind a wall aimed at the ground, rises to frame the subject.',
    shot: reveal({ durationInFrames: 120, subject: SUBJECT, endPosition: [0, 5, 11], kind: 'rise', amount: 3.6 , lens: DEMO_LENS }),
  },
  {
    id: 'Macro',
    title: 'Macro',
    description: 'Close approach on a small object, fov 20°, focus locked, micro drift.',
    shot: macro({ durationInFrames: 120, subject: [0, 2.15, 0], distance: [1.6, 0.6], azimuth: [-25, 15], elevation: [20, 8], seed: 7 }),
  },
  {
    id: 'DollyZoom',
    title: 'Dolly zoom',
    description: 'Camera pulls back while FOV narrows; subject keeps its frame height.',
    shot: dollyZoom({ durationInFrames: 120, subject: SUBJECT, direction: [0, 0.15, 1], distance: [5, 16], frameHeight: 3 }),
  },
  {
    id: 'Keyframes',
    title: 'Keyframes (spline + squad)',
    description: 'Uneven key timing, time-knotted spline position and aim, global easing.',
    shot: keyframeCamera({
      easing: Easing.sine.inOut,
      keys: [
        { frame: 0, position: [-11, 2.5, 3], target: [0, 1, 0], fov: 45 },
        { frame: 40, position: [-3, 1.4, 7], target: [0, 1.2, 0], fov: 35 },
        { frame: 100, position: [8, 4, 4], target: [0, 1, 0], fov: 40 },
        { frame: 149, position: [6, 7, -8], target: [0, 1, 0], fov: 50 },
      ],
    }),
  },
  {
    id: 'Sequence',
    title: 'Sequence: blend + cut',
    description: 'Orbit -> 30-frame blend -> dolly -> hard cut -> crane with handheld shake.',
    shot: sequenceShot,
  },
];
