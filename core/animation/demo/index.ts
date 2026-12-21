/**
 * Animation demo compositions for registration in src/Root.tsx.
 * Neutral technical previews only (not Style Pack presets).
 */
import type React from 'react';
import { EasingDemo, SpringsDemo, StaggerDemo, FieldsDemo, MorphDemo } from './AnimationDemos';

export interface DemoCompositionDef {
  id: string;
  component: React.ComponentType<Record<string, unknown>>;
  durationInFrames: number;
  fps: number;
  width: number;
  height: number;
  defaultProps: Record<string, unknown>;
}

const def = (id: string, component: React.FC, durationInFrames: number): DemoCompositionDef => ({
  id: `Core-Animation-${id}`,
  component: component as React.ComponentType<Record<string, unknown>>,
  durationInFrames,
  fps: 30,
  width: 1440,
  height: 2560,
  defaultProps: {},
});

export const compositions: DemoCompositionDef[] = [
  def('Easing', EasingDemo, 120),
  def('Springs', SpringsDemo, 150),
  def('Stagger', StaggerDemo, 150),
  def('Fields', FieldsDemo, 180),
  def('Morph', MorphDemo, 150),
];
