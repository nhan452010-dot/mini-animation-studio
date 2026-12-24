/** The full-screen effects as children of `<EffectComposer>`. Parameters may change every frame. */
import React, { useEffect, useLayoutEffect, useMemo } from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { useThree } from '@react-three/fiber';
import type { Effect } from 'postprocessing';
import { createCloudNoise } from '../cloud-noise';
import {
  CloudLayerEffect,
  type CloudLayerParams,
  FilmGrainEffect,
  type FilmGrainParams,
  HeightFogEffect,
  type HeightFogParams,
  InkOutlineEffect,
  type InkOutlineParams,
  LensBlurEffect,
  type LensBlurParams,
  LightShaftsEffect,
  type LightShaftsParams,
  VolumetricLightEffect,
  type VolumetricLightParams,
} from '../post';

const useEffectObject = <P extends object, E extends Effect & { setParams(params: P): void }>(create: () => E, params: P) => {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const effect = useMemo(create, []);
  const camera = useThree((state) => state.camera);
  useLayoutEffect(() => {
    effect.mainCamera = camera;
    effect.setParams(params);
  });
  useEffect(() => () => effect.dispose(), [effect]);
  return <primitive object={effect} />;
};

/** Grain that is the same every time a frame is rendered. Place it after tone mapping. */
export const FilmGrain: React.FC<Omit<FilmGrainParams, 'frame'>> = (props) => {
  const frame = useCurrentFrame();
  return useEffectObject(() => new FilmGrainEffect(), { ...props, frame });
};
export const HeightFog: React.FC<HeightFogParams> = (props) => useEffectObject(() => new HeightFogEffect(), props);
export const InkOutline: React.FC<InkOutlineParams> = (props) => useEffectObject(() => new InkOutlineEffect(), props);
/** Without `focusDistance` it follows the focus of the shot (`ShotCamera`). */
export const LensBlur: React.FC<LensBlurParams> = (props) => useEffectObject(() => new LensBlurEffect(), props);
export const LightShafts: React.FC<LightShaftsParams> = (props) => useEffectObject(() => new LightShaftsEffect(), props);
export const VolumetricLight: React.FC<VolumetricLightParams> = (props) => useEffectObject(() => new VolumetricLightEffect(), props);

export const CloudLayer: React.FC<Omit<CloudLayerParams, 'noise' | 'time'> & { noise?: CloudLayerParams['noise'] }> = ({ noise, ...props }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return useEffectObject(() => new CloudLayerEffect(), { ...props, noise: noise ?? createCloudNoise(), time: frame / fps });
};
