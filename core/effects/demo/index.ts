/** Effects laboratory compositions for src/Root.tsx: one per technique, neutral technical previews. */
import type { CompositionDef } from '../../render/compositions';
import { FORMATS } from '../../render/formats';
import { EffectsLab, type EffectsLabProps, LAB_FRAMES } from './EffectsLab';
import { TECHNIQUES } from './techniques';

const { width, height, fps } = FORMATS['vertical-9x16'];

export const compositions: CompositionDef[] = TECHNIQUES.map(({ id }) => ({
  id: `Core-Effects-${id}`,
  component: EffectsLab,
  durationInFrames: LAB_FRAMES,
  fps,
  width,
  height,
  defaultProps: { technique: id, off: false, label: true } satisfies EffectsLabProps,
}));
