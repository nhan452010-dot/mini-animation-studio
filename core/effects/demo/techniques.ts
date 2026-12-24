/** What the effects laboratory shows. The order is that of docs/SHADER_RESEARCH.md. */
export const TECHNIQUES = [
  { id: 'Film-Grain', title: 'Film grain by frame number' },
  { id: 'Height-Fog', title: 'Height fog with sun glow' },
  { id: 'Ink-Outline', title: 'Outlines from depth' },
  { id: 'Painterly', title: 'Painterly filter (Kuwahara)' },
  { id: 'Lens-Blur', title: 'Depth of field of a real lens' },
  { id: 'Bloom', title: 'Bloom' },
  { id: 'Light-Shafts', title: 'Light shafts, screen space' },
  { id: 'Volumetric-Light', title: 'Volumetric light through the shadow map' },
  { id: 'Ambient-Occlusion', title: 'Ambient occlusion (N8AO)' },
  { id: 'Soft-Sun', title: 'Soft shadows from a sun disc' },
  { id: 'Variance-Shadows', title: 'Blurred shadow map (VSM)' },
  { id: 'Daylight-Sky', title: 'Analytic daylight sky' },
  { id: 'Cloud-Layer', title: 'Ray-marched cloud layer' },
  { id: 'Grass', title: 'Instanced grass in the wind' },
  { id: 'Water', title: 'Waves with a floating object' },
  { id: 'Waterfall', title: 'Falling water' },
  { id: 'Cloth', title: 'Simulated cloth' },
  { id: 'Translucency', title: 'Light through thin material' },
  { id: 'Transmission', title: 'Clear material (Three.js transmission)' },
  { id: 'Noise-Surface', title: 'Procedural surface' },
  { id: 'Particles', title: 'Drifting particles' },
] as const;

export type TechniqueId = (typeof TECHNIQUES)[number]['id'];
