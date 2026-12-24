import React, { useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { EffectComposer, Bloom, ToneMapping, Vignette, DepthOfField } from "@react-three/postprocessing";
import { BlendFunction, Effect, ToneMappingMode } from "postprocessing";

const gradeFrag = /* glsl */ `
uniform float exposure;
uniform vec3 shadowTint;
uniform vec3 highlightTint;
uniform float splitStrength;
uniform float saturation;
uniform float contrast;
uniform float preToneMap;
uniform float shadowLift;
void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  vec3 c = inputColor.rgb;
  if (preToneMap > 0.5) {
    outputColor = vec4(c * exposure, inputColor.a);
    return;
  }
  const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);
  float l = dot(c, LUMA);
  // split toning: cool shadows, warm highlights (CELESTIAL Visual DNA).
  // Multiplicative + luminance-normalised so it never crushes shadows to black.
  float sh = pow(1.0 - smoothstep(0.0, 0.45, l), 1.5);
  float hi = smoothstep(0.35, 1.0, l);
  vec3 shT = shadowTint / max(dot(shadowTint, LUMA), 1e-3);
  vec3 hiT = highlightTint / max(dot(highlightTint, LUMA), 1e-3);
  c *= mix(vec3(1.0), shT, sh * splitStrength);
  c *= mix(vec3(1.0), hiT, hi * splitStrength);
  // painterly lifted blacks, tinted with the shadow colour (matte, never pure black)
  c += shadowTint * shadowLift * (1.0 - smoothstep(0.0, 0.2, l));
  // gentle filmic contrast around perceptual mid-grey (linear 0.214)
  c = max(c, 0.0);
  c = 0.214 * pow(c / 0.214, vec3(contrast));
  float l2 = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(vec3(l2), c, saturation);
  outputColor = vec4(c, inputColor.a);
}
`;

class GradeEffect extends Effect {
  constructor(params: { pre: boolean; exposure: number; shadowTint: string; highlightTint: string; split: number; saturation: number; contrast: number; lift: number }) {
    super("CelestialGrade" + (params.pre ? "Pre" : "Post"), gradeFrag, {
      blendFunction: BlendFunction.NORMAL,
      uniforms: new Map<string, THREE.Uniform>([
        ["exposure", new THREE.Uniform(params.exposure)],
        ["shadowTint", new THREE.Uniform(new THREE.Color(params.shadowTint))],
        ["highlightTint", new THREE.Uniform(new THREE.Color(params.highlightTint))],
        ["splitStrength", new THREE.Uniform(params.split)],
        ["saturation", new THREE.Uniform(params.saturation)],
        ["contrast", new THREE.Uniform(params.contrast)],
        ["preToneMap", new THREE.Uniform(params.pre ? 1 : 0)],
        ["shadowLift", new THREE.Uniform(params.lift)],
      ]),
    });
  }
}

/**
 * The library's `Noise` effect with the time of the frame instead of its running clock: the same grain,
 * but a frame comes out identical every time it is rendered.
 */
class GrainEffect extends Effect {
  constructor() {
    super(
      "CelestialGrain",
      /* glsl */ `
uniform float grainTime;
void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  vec3 noise = vec3(rand(uv * (1.0 + grainTime)));
  outputColor = vec4(min(inputColor.rgb * noise, vec3(1.0)), inputColor.a);
}`,
      { blendFunction: BlendFunction.SOFT_LIGHT, uniforms: new Map([["grainTime", new THREE.Uniform(0)]]) },
    );
  }
}

const Grain: React.FC<{ opacity: number }> = ({ opacity }) => {
  const time = useCurrentFrame() / useVideoConfig().fps;
  const effect = useMemo(() => new GrainEffect(), []);
  useLayoutEffect(() => {
    effect.uniforms.get("grainTime")!.value = time;
    effect.blendMode.opacity.value = opacity;
  }, [effect, time, opacity]);
  return <primitive object={effect} />;
};

export type CinematicPostProps = {
  exposure?: number;
  bloomIntensity?: number;
  bloomThreshold?: number;
  bloomSmoothing?: number;
  bloomRadius?: number;
  toneMapping?: "aces" | "agx" | "neutral";
  /** Split-tone colours: 0.5 grey = neutral; values are display-referred tints. */
  shadowTint?: string;
  highlightTint?: string;
  splitStrength?: number;
  /** Adds a little shadow-tinted light to the darkest values (linear, after tone mapping). */
  shadowLift?: number;
  saturation?: number;
  contrast?: number;
  vignette?: number;
  grain?: number;
  /** World-space focus (metres from camera) and in-focus range. */
  dof?: { focusDistance: number; focusRange: number; bokehScale: number } | null;
};

/** Shared cinematic post stack: bloom → exposure → tone mapping → grade → vignette → grain. */
export const CinematicPost: React.FC<CinematicPostProps> = ({
  exposure = 1,
  bloomIntensity = 0.9,
  bloomThreshold = 0.75,
  bloomSmoothing = 0.25,
  bloomRadius = 0.75,
  toneMapping = "aces",
  shadowTint = "#7f86a8",
  highlightTint = "#ffd9a0",
  splitStrength = 0.25,
  shadowLift = 0.035,
  saturation = 1.0,
  contrast = 1.0,
  vignette = 0.38,
  grain = 0.035,
  dof = null,
}) => {
  const pre = useMemo(
    () => new GradeEffect({ pre: true, exposure, shadowTint, highlightTint, split: splitStrength, saturation, contrast, lift: shadowLift }),
    [exposure, shadowTint, highlightTint, splitStrength, saturation, contrast, shadowLift],
  );
  const post = useMemo(
    () => new GradeEffect({ pre: false, exposure, shadowTint, highlightTint, split: splitStrength, saturation, contrast, lift: shadowLift }),
    [exposure, shadowTint, highlightTint, splitStrength, saturation, contrast, shadowLift],
  );
  const mode = toneMapping === "agx" ? ToneMappingMode.AGX : toneMapping === "neutral" ? ToneMappingMode.NEUTRAL : ToneMappingMode.ACES_FILMIC;
  const effects: React.ReactElement[] = [];
  if (dof) effects.push(<DepthOfField key="dof" worldFocusDistance={dof.focusDistance} worldFocusRange={dof.focusRange} bokehScale={dof.bokehScale} />);
  effects.push(<Bloom key="bloom" intensity={bloomIntensity} luminanceThreshold={bloomThreshold} luminanceSmoothing={bloomSmoothing} radius={bloomRadius} mipmapBlur />);
  effects.push(<primitive key="pre" object={pre} />);
  effects.push(<ToneMapping key="tm" mode={mode} />);
  effects.push(<primitive key="post" object={post} />);
  effects.push(<Vignette key="vig" offset={0.32} darkness={vignette} />);
  effects.push(<Grain key="grain" opacity={grain} />);
  return (
    <EffectComposer multisampling={0} frameBufferType={THREE.HalfFloatType}>
      {effects}
    </EffectComposer>
  );
};
