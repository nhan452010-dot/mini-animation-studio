/**
 * Camera demo compositions for registration in src/Root.tsx.
 * Neutral technical previews only (not Style Pack presets).
 */
import { CameraDemo, type CameraDemoProps } from './CameraDemo';
import { demoShots } from './shots';

export interface DemoCompositionDef<P extends Record<string, unknown> = Record<string, unknown>> {
  id: string;
  component: React.ComponentType<P>;
  durationInFrames: number;
  fps: number;
  width: number;
  height: number;
  defaultProps: P;
}

export const compositions: DemoCompositionDef<CameraDemoProps & Record<string, unknown>>[] = demoShots.map((d) => ({
  id: `Core-Camera-${d.id}`,
  component: CameraDemo as React.ComponentType<CameraDemoProps & Record<string, unknown>>,
  durationInFrames: d.shot.durationInFrames,
  fps: 30,
  width: 1440,
  height: 2560,
  defaultProps: { shotId: d.id, hud: true },
}));
