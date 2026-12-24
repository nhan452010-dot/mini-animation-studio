/**
 * Full-screen effects for `postprocessing`. They carry no style: colours, strengths and sizes are
 * parameters. Sizes are fractions of the picture height, so a half-size preview shows the same effect
 * as the full-size render, and time is always a parameter, never a clock.
 */
import { BlendFunction, Effect, EffectAttribute } from 'postprocessing';
import {
  Camera,
  Color,
  type ColorRepresentation,
  type Data3DTexture,
  type DirectionalLight,
  Matrix4,
  type PerspectiveCamera,
  Uniform,
  Vector2,
  Vector3,
  type WebGLRenderer,
} from 'three';
import { circleOfConfusion, DEFAULT_SENSOR_MM, fovToFocalLength } from '../camera/lens';
import { CAMERA_GLSL, DITHER_GLSL, HASH_GLSL } from './glsl';

export type Triple = readonly [number, number, number];

type Uniforms = Record<string, unknown>;

/** An effect whose parameters are set all at once, every frame. */
abstract class ParamEffect<P extends object> extends Effect {
  constructor(name: string, fragment: string, uniforms: Uniforms, options: { attributes?: EffectAttribute; defines?: Record<string, string> } = {}) {
    super(name, fragment, {
      blendFunction: BlendFunction.NORMAL,
      attributes: options.attributes ?? EffectAttribute.NONE,
      uniforms: new Map(Object.entries(uniforms).map(([key, value]) => [key, new Uniform(value)])),
      defines: new Map(Object.entries(options.defines ?? {})),
    });
  }

  abstract setParams(params: P): void;

  protected uniform<T>(name: string): Uniform<T> {
    return this.uniforms.get(name) as Uniform<T>;
  }

  protected setDefine(name: string, value: string): void {
    if (this.defines.get(name) === value) return;
    this.defines.set(name, value);
    this.setChanged();
  }
}

/**
 * Adds the camera that the picture is drawn with, read again for every frame. `mainCamera` must be set
 * (the components in react/post.tsx do it): `EffectPass` does not pass its own camera on to the effects.
 */
abstract class CameraEffect<P extends object> extends ParamEffect<P> {
  protected camera: Camera = new Camera();

  constructor(name: string, fragment: string, uniforms: Uniforms, options: { attributes?: EffectAttribute; defines?: Record<string, string> } = {}) {
    super(name, fragment, { fxClipToWorld: new Matrix4(), fxCameraPosition: new Vector3(), fxNearFar: new Vector2(0.1, 1000), ...uniforms }, options);
  }

  override set mainCamera(camera: Camera) {
    this.camera = camera;
  }

  override update(_renderer: WebGLRenderer): void {
    const { near = 0.1, far = 1000 } = this.camera as PerspectiveCamera;
    this.uniform<Vector2>('fxNearFar').value.set(near, far);
    this.uniform<Matrix4>('fxClipToWorld').value.multiplyMatrices(this.camera.matrixWorld, this.camera.projectionMatrixInverse);
    this.uniform<Vector3>('fxCameraPosition').value.setFromMatrixPosition(this.camera.matrixWorld);
  }
}

const unit = (v: Triple): Vector3 => new Vector3(v[0], v[1], v[2]).normalize();

// ───────────────────────────── Film grain ─────────────────────────────

export interface FilmGrainParams {
  /** Frame number; the only thing that changes the pattern. */
  frame: number;
  /** Peak brightness change in the mid-tones, 0 to 1. */
  strength?: number;
  /** Grain size as a fraction of the picture height. Below one pixel it stays one pixel. */
  size?: number;
}

/**
 * Grain that depends on the frame number alone, so the same frame always comes out identical. The
 * `Noise` effect of the library follows the clock and differs from one render to the next.
 * Use it after tone mapping.
 */
export class FilmGrainEffect extends ParamEffect<FilmGrainParams> {
  constructor() {
    super(
      'FilmGrain',
      /* glsl */ `
uniform float grainFrame;
uniform float grainStrength;
uniform float grainSize;
${HASH_GLSL}
void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
  vec2 cell = floor(uv * resolution / max(1.0, grainSize * resolution.y));
  float n = fxHash13(vec3(cell, grainFrame)) + fxHash13(vec3(cell + 71.7, grainFrame + 0.5)) - 1.0;
  float l = clamp(dot(inputColor.rgb, vec3(0.2126, 0.7152, 0.0722)), 0.0, 1.0);
  float response = 4.0 * sqrt(l) * (1.0 - sqrt(l));
  outputColor = vec4(max(inputColor.rgb * (1.0 + n * grainStrength * response), 0.0), inputColor.a);
}`,
      { grainFrame: 0, grainStrength: 0.1, grainSize: 0 },
    );
  }

  setParams({ frame, strength = 0.12, size = 1 / 1280 }: FilmGrainParams): void {
    this.uniform<number>('grainFrame').value = frame % 4096;
    this.uniform<number>('grainStrength').value = strength;
    this.uniform<number>('grainSize').value = size;
  }
}

// ───────────────────────────── Height fog ─────────────────────────────

export interface HeightFogParams {
  color?: ColorRepresentation;
  /** Colour of the fog when looking towards the sun. */
  sunColor?: ColorRepresentation;
  /** Direction from the scene towards the sun. */
  sunDirection?: Triple;
  /** How tight the sun's glow is. */
  sunFocus?: number;
  /** Fog per unit of distance at `baseHeight`. */
  density?: number;
  /** How fast the fog thins out with height (per unit). 0 is ordinary distance fog. */
  heightFalloff?: number;
  baseHeight?: number;
  /** Distance from the camera that stays clear. */
  start?: number;
  maxOpacity?: number;
  /** How much of the fog covers the background, where nothing was drawn. */
  background?: number;
}

/** Distance and height fog, integrated exactly along the ray; brighter towards the sun. */
export class HeightFogEffect extends CameraEffect<HeightFogParams> {
  constructor() {
    super(
      'HeightFog',
      /* glsl */ `
uniform vec3 fogTint;
uniform vec3 fogSunTint;
uniform vec3 fogSunDirection;
uniform float fogSunFocus;
uniform float fogAmount;
uniform float fogFalloff;
uniform float fogBase;
uniform float fogStart;
uniform float fogLimit;
uniform float fogBackground;
${CAMERA_GLSL}
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  vec3 ray = fxViewRay(uv);
  float far = depth >= 1.0 ? 1.0 : 0.0;
  float distance = far > 0.5 ? fxNearFar.y : length(fxWorldPosition(uv, depth) - fxCameraPosition);
  float reach = max(0.0, distance - fogStart);
  float startHeight = fxCameraPosition.y + ray.y * fogStart - fogBase;
  float slope = fogFalloff * ray.y;
  float x = slope * reach;
  float along = abs(x) < 1e-3 ? reach * (1.0 - 0.5 * x) : (1.0 - exp(-clamp(x, -60.0, 60.0))) / slope;
  float thickness = fogAmount * exp(-clamp(fogFalloff * startHeight, -20.0, 60.0)) * along;
  float opacity = min(1.0 - exp(-max(thickness, 0.0)), fogLimit) * mix(1.0, fogBackground, far);
  float glow = pow(max(dot(ray, fogSunDirection), 0.0), fogSunFocus);
  outputColor = vec4(mix(inputColor.rgb, mix(fogTint, fogSunTint, glow), opacity), inputColor.a);
}`,
      {
        fogTint: new Color(),
        fogSunTint: new Color(),
        fogSunDirection: new Vector3(0, 1, 0),
        fogSunFocus: 8,
        fogAmount: 0,
        fogFalloff: 0,
        fogBase: 0,
        fogStart: 0,
        fogLimit: 1,
        fogBackground: 1,
      },
      { attributes: EffectAttribute.DEPTH },
    );
  }

  setParams(p: HeightFogParams): void {
    this.uniform<Color>('fogTint').value.set(p.color ?? '#9aa4b0');
    this.uniform<Color>('fogSunTint').value.set(p.sunColor ?? p.color ?? '#9aa4b0');
    this.uniform<Vector3>('fogSunDirection').value.copy(unit(p.sunDirection ?? [0, 1, 0]));
    this.uniform<number>('fogSunFocus').value = p.sunFocus ?? 8;
    this.uniform<number>('fogAmount').value = p.density ?? 0.05;
    this.uniform<number>('fogFalloff').value = p.heightFalloff ?? 0.3;
    this.uniform<number>('fogBase').value = p.baseHeight ?? 0;
    this.uniform<number>('fogStart').value = p.start ?? 0;
    this.uniform<number>('fogLimit').value = p.maxOpacity ?? 1;
    this.uniform<number>('fogBackground').value = p.background ?? 1;
  }
}

// ───────────────────────────── Outlines ─────────────────────────────

export interface InkOutlineParams {
  color?: ColorRepresentation;
  /** Line width as a fraction of the picture height. */
  width?: number;
  opacity?: number;
  /** Depth step that counts as an edge, relative to the distance (0.02 = 2 %). */
  depthThreshold?: number;
  /** Angle in degrees between two faces that counts as a crease. 0 draws silhouettes only. */
  creaseAngle?: number;
  /** Lines fade out between these distances from the camera. */
  fade?: readonly [near: number, far: number];
}

/** Lines along silhouettes and creases, found in the depth picture alone. */
export class InkOutlineEffect extends CameraEffect<InkOutlineParams> {
  constructor() {
    super(
      'InkOutline',
      /* glsl */ `
uniform vec3 inkColor;
uniform float inkWidth;
uniform float inkOpacity;
uniform float inkDepth;
uniform float inkCrease;
uniform vec2 inkFade;
${CAMERA_GLSL}
float inkInverseDistance(vec2 at) {
  return 1.0 / max(fxDistance(readDepth(at)), 1e-4);
}
#ifdef INK_CREASES
vec3 inkNormal(vec2 at, vec2 dx, vec2 dy) {
  vec3 p = fxWorldPosition(at, readDepth(at));
  vec3 a = fxWorldPosition(at + dx, readDepth(at + dx)) - p;
  vec3 b = fxWorldPosition(at + dy, readDepth(at + dy)) - p;
  return normalize(cross(a, b));
}
float inkFold(vec3 a, vec3 b) {
  return smoothstep(inkCrease, inkCrease - 0.12, abs(dot(a, b)));
}
#endif
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  float half_ = max(0.5, 0.5 * inkWidth * resolution.y);
  vec2 dx = vec2(half_ * texelSize.x, 0.0);
  vec2 dy = vec2(0.0, half_ * texelSize.y);
  float centre = 1.0 / max(fxDistance(depth), 1e-4);
  float right = inkInverseDistance(uv + dx);
  float left = inkInverseDistance(uv - dx);
  float up = inkInverseDistance(uv + dy);
  float down = inkInverseDistance(uv - dy);
  // One over the distance is linear across a flat face, so its second difference is zero there at any angle.
  float nearest = max(centre, max(max(right, left), max(up, down)));
  float step_ = max(abs(right + left - 2.0 * centre), abs(up + down - 2.0 * centre)) / nearest;
  float edge = smoothstep(inkDepth, inkDepth * 2.0, step_);
  // At the border of the picture there is no neighbour to compare with.
  vec2 border = min(uv, 1.0 - uv);
  float inside = step(2.0 * dx.x, border.x) * step(2.0 * dy.y, border.y);
#ifdef INK_CREASES
  if (edge < 1.0 && depth < 1.0) {
    vec3 across = inkNormal(uv + dx, dx, dy);
    vec3 back = inkNormal(uv - dx, -dx, -dy);
    vec3 above = inkNormal(uv + dy, dx, dy);
    vec3 below = inkNormal(uv - dy, -dx, -dy);
    edge = max(edge, max(inkFold(across, back), inkFold(above, below)));
  }
#endif
  float fade = 1.0 - smoothstep(inkFade.x, inkFade.y, 1.0 / nearest);
  outputColor = vec4(mix(inputColor.rgb, inkColor, edge * inside * fade * inkOpacity), inputColor.a);
}`,
      { inkColor: new Color(), inkWidth: 0, inkOpacity: 1, inkDepth: 0.02, inkCrease: 0.8, inkFade: new Vector2(1e5, 1e6) },
      { attributes: EffectAttribute.DEPTH, defines: { INK_CREASES: '1' } },
    );
  }

  setParams(p: InkOutlineParams): void {
    const crease = p.creaseAngle ?? 35;
    this.uniform<Color>('inkColor').value.set(p.color ?? '#101216');
    this.uniform<number>('inkWidth').value = p.width ?? 0.002;
    this.uniform<number>('inkOpacity').value = p.opacity ?? 1;
    this.uniform<number>('inkDepth').value = p.depthThreshold ?? 0.02;
    this.uniform<number>('inkCrease').value = Math.cos((crease * Math.PI) / 180);
    this.uniform<Vector2>('inkFade').value.set(p.fade?.[0] ?? 1e5, p.fade?.[1] ?? 1e6);
    if (crease > 0 !== this.defines.has('INK_CREASES')) {
      if (crease > 0) this.defines.set('INK_CREASES', '1');
      else this.defines.delete('INK_CREASES');
      this.setChanged();
    }
  }
}

// ───────────────────────────── Lens blur ─────────────────────────────

export interface LensBlurParams {
  /** Distance in focus (world units, taken as metres). Default: what the shot set on the camera. */
  focusDistance?: number;
  /** f-stop; smaller blurs more. */
  aperture?: number;
  /** Multiplies the physical blur, for scenes that are not built in metres. */
  scale?: number;
  /** Largest blur circle as a fraction of the picture height. */
  maxBlur?: number;
  /** Samples per pixel, 16 to 128. */
  samples?: number;
}

/**
 * Depth of field with the blur of a real lens (`core/camera/lens`): the field of view gives the focal
 * length, the f-stop the opening. One gather pass over a golden-angle disc.
 */
export class LensBlurEffect extends CameraEffect<LensBlurParams> {
  private params: LensBlurParams = {};

  constructor() {
    super(
      'LensBlur',
      /* glsl */ `
uniform float blurFocus;
uniform float blurGain;
uniform float blurMax;
${CAMERA_GLSL}
${DITHER_GLSL}
float blurCircle(float distance) {
  // Radius of the blur circle as a fraction of the picture height; negative in front of the focus.
  return clamp(blurGain * (distance - blurFocus) / max(distance, 1e-3), -blurMax, blurMax);
}
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  float centreDistance = fxDistance(depth);
  float centre = blurCircle(centreDistance);
  float turn = fxDither(gl_FragCoord.xy) * 6.2831853;
  // Look around first: how wide are the circles that reach this pixel? Sharp areas end here, and
  // elsewhere all samples fall where the light comes from.
  float disc = abs(centre);
  for (int i = 1; i <= 24; i++) {
    float ring = sqrt(float(i) / 24.0) * blurMax;
    float angle = float(i) * 2.39996323 + turn;
    vec2 at = uv + vec2(cos(angle) / aspect, sin(angle)) * ring;
    float circle = abs(blurCircle(fxDistance(readDepth(at))));
    if (circle > ring * 0.8) disc = max(disc, circle);
  }
  if (disc < 0.5 / resolution.y) {
    outputColor = inputColor;
    return;
  }
  float pixel = 1.0 / resolution.y;
  float dot_ = 0.5642 * pixel; // radius of a circle with the area of one pixel
  float area = disc * disc / float(BLUR_SAMPLES); // picture area each sample stands for, over pi
  // A blur circle spreads its light evenly over its own area.
  float total = dot_ * dot_ / pow(max(abs(centre), dot_), 2.0);
  vec3 sum = inputColor.rgb * total;
  for (int i = 1; i <= BLUR_SAMPLES; i++) {
    float ring = sqrt((float(i) - 0.5) / float(BLUR_SAMPLES)) * disc;
    float angle = float(i) * 2.39996323 + turn;
    vec2 at = uv + vec2(cos(angle) / aspect, sin(angle)) * ring;
    float sampleDistance = fxDistance(readDepth(at));
    float circle = blurCircle(sampleDistance);
    // What lies behind this pixel may not bleed over it more than the pixel itself is blurred.
    float reach = sampleDistance > centreDistance ? min(abs(circle), abs(centre)) : abs(circle);
    float weight = smoothstep(ring - pixel, ring + pixel, reach) * area / pow(max(reach, dot_), 2.0);
    sum += min(texture2D(inputBuffer, at).rgb, vec3(64.0)) * weight;
    total += weight;
  }
  outputColor = vec4(sum / total, inputColor.a);
}`,
      { blurFocus: 10, blurGain: 0, blurMax: 0.02 },
      { attributes: EffectAttribute.DEPTH | EffectAttribute.CONVOLUTION, defines: { BLUR_SAMPLES: '64' } },
    );
  }

  setParams(params: LensBlurParams): void {
    this.params = params;
    this.setDefine('BLUR_SAMPLES', String(Math.round(Math.min(128, Math.max(16, params.samples ?? 64)))));
  }

  override update(renderer: WebGLRenderer): void {
    super.update(renderer);
    const camera = this.camera as PerspectiveCamera;
    const focus = this.params.focusDistance ?? camera.focus;
    this.uniform<number>('blurFocus').value = focus;
    this.uniform<number>('blurGain').value = lensBlurRadius(camera.fov, this.params.aperture ?? 2.8, focus) * (this.params.scale ?? 1);
    this.uniform<number>('blurMax').value = (this.params.maxBlur ?? 0.03) / 2;
  }
}

/** Radius of the blur circle of something infinitely far away, as a fraction of the picture height. */
export const lensBlurRadius = (fovDegrees: number, aperture: number, focusDistance: number): number =>
  circleOfConfusion(fovToFocalLength(fovDegrees), aperture, focusDistance, 1e9) / DEFAULT_SENSOR_MM / 2;

// ───────────────────────────── Light shafts (screen space) ─────────────────────────────

export interface LightShaftsParams {
  /** Direction from the scene towards the sun. */
  sunDirection: Triple;
  color?: ColorRepresentation;
  strength?: number;
  /** Length of the shafts as a fraction of the way to the sun, 0 to 1. */
  length?: number;
  /** Size of the bright area around the sun, as a fraction of the picture height. */
  sunSize?: number;
  samples?: number;
}

/** Shafts that fan out from a sun in or near the picture: cheap, and gone when the sun leaves it. */
export class LightShaftsEffect extends CameraEffect<LightShaftsParams> {
  private sun = new Vector3(0, 1, 0);
  private strength = 1;

  constructor() {
    super(
      'LightShafts',
      /* glsl */ `
uniform vec2 shaftSun;
uniform vec3 shaftColor;
uniform float shaftStrength;
uniform float shaftLength;
uniform float shaftSize;
${DITHER_GLSL}
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  vec3 light = vec3(0.0);
  if (shaftStrength > 0.0) {
    vec2 stride = (shaftSun - uv) * shaftLength / float(SHAFT_SAMPLES);
    vec2 at = uv + stride * fxDither(gl_FragCoord.xy);
    float sum = 0.0;
    float fade = 1.0;
    for (int i = 0; i < SHAFT_SAMPLES; i++) {
      vec2 toSun = (at - shaftSun) * vec2(aspect, 1.0);
      float glow = exp(-dot(toSun, toSun) / (shaftSize * shaftSize));
      sum += step(1.0, readDepth(clamp(at, 0.0, 1.0))) * glow * fade;
      fade *= SHAFT_DECAY;
      at += stride;
    }
    light = shaftColor * shaftStrength * sum / float(SHAFT_SAMPLES);
  }
  outputColor = vec4(inputColor.rgb + light, inputColor.a);
}`,
      { shaftSun: new Vector2(), shaftColor: new Color(), shaftStrength: 0, shaftLength: 0.9, shaftSize: 0.3 },
      { attributes: EffectAttribute.DEPTH, defines: { SHAFT_SAMPLES: '48', SHAFT_DECAY: '0.98' } },
    );
  }

  setParams(p: LightShaftsParams): void {
    this.sun.copy(unit(p.sunDirection));
    this.strength = p.strength ?? 1;
    this.uniform<Color>('shaftColor').value.set(p.color ?? '#ffffff');
    this.uniform<number>('shaftLength').value = p.length ?? 0.9;
    this.uniform<number>('shaftSize').value = p.sunSize ?? 0.3;
    this.setDefine('SHAFT_SAMPLES', String(p.samples ?? 48));
  }

  override update(renderer: WebGLRenderer): void {
    super.update(renderer);
    const view = this.sun.clone().transformDirection(this.camera.matrixWorldInverse);
    const facing = Math.min(1, Math.max(0, -view.z * 4));
    this.uniform<number>('shaftStrength').value = this.strength * facing;
    if (facing === 0) return;
    const clip = view.applyMatrix4(this.camera.projectionMatrix);
    this.uniform<Vector2>('shaftSun').value.set(clip.x * 0.5 + 0.5, clip.y * 0.5 + 0.5);
  }
}

// ───────────────────────────── Volumetric light ─────────────────────────────

export interface VolumetricLightParams {
  /** Directional light with `castShadow`; its shadow map is what cuts the beams. */
  light: DirectionalLight | null;
  color?: ColorRepresentation;
  /** Light scattered per unit of lit air. */
  density?: number;
  /** How fast the haze thins out with height (per unit). */
  heightFalloff?: number;
  baseHeight?: number;
  maxDistance?: number;
  /** Scattering towards the viewer: 0 even in all directions, 0.8 strongest looking at the sun. */
  anisotropy?: number;
  steps?: number;
}

/** Beams in hazy air, marched through the light's shadow map. They stay when the sun is out of frame. */
export class VolumetricLightEffect extends CameraEffect<VolumetricLightParams> {
  private light: DirectionalLight | null = null;

  constructor() {
    super(
      'VolumetricLight',
      /* glsl */ `
uniform highp sampler2DShadow beamShadow;
uniform mat4 beamMatrix;
uniform vec3 beamDirection;
uniform vec3 beamColor;
uniform float beamDensity;
uniform float beamFalloff;
uniform float beamBase;
uniform float beamDistance;
uniform float beamAnisotropy;
${CAMERA_GLSL}
${DITHER_GLSL}
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  vec3 ray = fxViewRay(uv);
  float reach = min(beamDistance, depth >= 1.0 ? beamDistance : length(fxWorldPosition(uv, depth) - fxCameraPosition));
  float stride = reach / float(BEAM_STEPS);
  float travelled = stride * fxDither(gl_FragCoord.xy);
  float lit = 0.0;
  float thickness = 0.0;
  for (int i = 0; i < BEAM_STEPS; i++) {
    vec3 at = fxCameraPosition + ray * travelled;
    float air = beamDensity * exp(-max(at.y - beamBase, 0.0) * beamFalloff) * stride;
    vec4 inShadowMap = beamMatrix * vec4(at, 1.0);
    vec3 coord = inShadowMap.xyz / inShadowMap.w;
    float open = 1.0;
    if (all(greaterThan(coord, vec3(0.0))) && all(lessThan(coord, vec3(1.0)))) open = texture(beamShadow, coord);
    thickness += air;
    lit += open * air * exp(-thickness);
    travelled += stride;
  }
  float g = beamAnisotropy;
  float phase = (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * dot(ray, beamDirection), 1.5);
  outputColor = vec4(inputColor.rgb * exp(-thickness) + beamColor * lit * phase, inputColor.a);
}`,
      {
        beamShadow: null,
        beamMatrix: new Matrix4(),
        beamDirection: new Vector3(0, 1, 0),
        beamColor: new Color(),
        beamDensity: 0,
        beamFalloff: 0,
        beamBase: 0,
        beamDistance: 50,
        beamAnisotropy: 0.4,
      },
      { attributes: EffectAttribute.DEPTH, defines: { BEAM_STEPS: '32' } },
    );
  }

  setParams(p: VolumetricLightParams): void {
    this.light = p.light;
    this.uniform<Color>('beamColor').value.set(p.color ?? '#ffffff');
    this.uniform<number>('beamDensity').value = p.density ?? 0.03;
    this.uniform<number>('beamFalloff').value = p.heightFalloff ?? 0.1;
    this.uniform<number>('beamBase').value = p.baseHeight ?? 0;
    this.uniform<number>('beamDistance').value = p.maxDistance ?? 50;
    this.uniform<number>('beamAnisotropy').value = p.anisotropy ?? 0.4;
    this.setDefine('BEAM_STEPS', String(p.steps ?? 32));
  }

  /** The shadow map is drawn with the scene, before this effect runs, so it always belongs to this frame. */
  override update(renderer: WebGLRenderer): void {
    super.update(renderer);
    const { light } = this;
    if (!light) return;
    this.uniform<unknown>('beamShadow').value = light.shadow.map?.depthTexture ?? null;
    this.uniform<Matrix4>('beamMatrix').value.copy(light.shadow.matrix);
    const target = new Vector3().setFromMatrixPosition(light.target.matrixWorld);
    this.uniform<Vector3>('beamDirection').value.setFromMatrixPosition(light.matrixWorld).sub(target).normalize();
  }
}

// ───────────────────────────── Cloud layer ─────────────────────────────

export interface CloudLayerParams {
  /** From `createCloudNoise()`. */
  noise: Data3DTexture;
  /** Seconds; moves the clouds. */
  time: number;
  bottom?: number;
  top?: number;
  /** 0 clear sky, 1 overcast. */
  coverage?: number;
  density?: number;
  /** Size of one cloud pattern in world units. */
  scale?: number;
  /** World units per second. */
  wind?: readonly [x: number, z: number];
  sunDirection?: Triple;
  sunColor?: ColorRepresentation;
  shadeColor?: ColorRepresentation;
  /** Clouds fade out towards this distance. */
  maxDistance?: number;
  steps?: number;
}

/** A layer of clouds between two heights, ray-marched; the camera may be under, in or above it. */
export class CloudLayerEffect extends CameraEffect<CloudLayerParams> {
  constructor() {
    super(
      'CloudLayer',
      /* glsl */ `
uniform highp sampler3D cloudNoise;
uniform vec3 cloudOffset;
uniform vec2 cloudHeights;
uniform float cloudCoverage;
uniform float cloudDensity;
uniform float cloudScale;
uniform vec3 cloudSun;
uniform vec3 cloudLight;
uniform vec3 cloudShade;
uniform float cloudFar;
${CAMERA_GLSL}
${DITHER_GLSL}
float cloudAt(vec3 at) {
  float h = (at.y - cloudHeights.x) / (cloudHeights.y - cloudHeights.x);
  if (h <= 0.0 || h >= 1.0) return 0.0;
  // Flat below, rounded on top.
  float profile = smoothstep(0.0, 0.12, h) * smoothstep(1.0, 0.35, h);
  vec3 p = (at + cloudOffset) / cloudScale;
  float shape = texture(cloudNoise, p).r;
  float detail = texture(cloudNoise, p * 3.7 + 0.31).g;
  float body = shape * profile - (1.0 - cloudCoverage);
  return clamp((body - (1.0 - detail) * 0.18) * 4.0, 0.0, 1.0) * cloudDensity;
}
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  vec3 ray = fxViewRay(uv);
  float limit = depth >= 1.0 ? cloudFar : min(cloudFar, length(fxWorldPosition(uv, depth) - fxCameraPosition));
  float dy = abs(ray.y) < 1e-4 ? 1e-4 : ray.y;
  float a = (cloudHeights.x - fxCameraPosition.y) / dy;
  float b = (cloudHeights.y - fxCameraPosition.y) / dy;
  float enter = max(0.0, min(a, b));
  float leave = min(limit, max(a, b));
  vec3 light = vec3(0.0);
  float through = 1.0;
  if (leave > enter) {
    float stride = (leave - enter) / float(CLOUD_STEPS);
    float travelled = enter + stride * fxDither(gl_FragCoord.xy);
    float towardsSun = dot(ray, cloudSun);
    float phase = 0.6 + 1.4 * pow(max(towardsSun, 0.0), 6.0);
    float sunStride = (cloudHeights.y - cloudHeights.x) * 0.22;
    for (int i = 0; i < CLOUD_STEPS; i++) {
      vec3 at = fxCameraPosition + ray * travelled;
      float d = cloudAt(at);
      if (d > 0.0) {
        float over = cloudAt(at + cloudSun * sunStride) + cloudAt(at + cloudSun * sunStride * 2.5);
        float sun = exp(-over * sunStride * 1.2);
        vec3 lit = cloudShade + cloudLight * sun * phase;
        float absorbed = 1.0 - exp(-d * stride);
        light += through * absorbed * lit;
        through *= 1.0 - absorbed;
        if (through < 0.02) break;
      }
      travelled += stride;
    }
    float fade = 1.0 - smoothstep(cloudFar * 0.5, cloudFar, enter);
    light *= fade;
    through = mix(1.0, through, fade);
  }
  outputColor = vec4(inputColor.rgb * through + light, inputColor.a);
}`,
      {
        cloudNoise: null,
        cloudOffset: new Vector3(),
        cloudHeights: new Vector2(20, 40),
        cloudCoverage: 0.5,
        cloudDensity: 0.1,
        cloudScale: 80,
        cloudSun: new Vector3(0, 1, 0),
        cloudLight: new Color(),
        cloudShade: new Color(),
        cloudFar: 400,
      },
      { attributes: EffectAttribute.DEPTH, defines: { CLOUD_STEPS: '40' } },
    );
  }

  setParams(p: CloudLayerParams): void {
    const wind = p.wind ?? [1, 0];
    this.uniform<Data3DTexture>('cloudNoise').value = p.noise;
    this.uniform<Vector3>('cloudOffset').value.set(-wind[0] * p.time, 0, -wind[1] * p.time);
    this.uniform<Vector2>('cloudHeights').value.set(p.bottom ?? 20, p.top ?? 40);
    this.uniform<number>('cloudCoverage').value = p.coverage ?? 0.5;
    this.uniform<number>('cloudDensity').value = p.density ?? 0.3;
    this.uniform<number>('cloudScale').value = p.scale ?? 80;
    this.uniform<Vector3>('cloudSun').value.copy(unit(p.sunDirection ?? [0, 1, 0]));
    this.uniform<Color>('cloudLight').value.set(p.sunColor ?? '#ffffff');
    this.uniform<Color>('cloudShade').value.set(p.shadeColor ?? '#5b6470');
    this.uniform<number>('cloudFar').value = p.maxDistance ?? 400;
    this.setDefine('CLOUD_STEPS', String(p.steps ?? 40));
  }
}
