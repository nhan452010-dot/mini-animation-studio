/**
 * Additions to Three.js's own lit materials. The material keeps its lights, shadows, maps and fog;
 * a patch only inserts code at a named step of its shader. Patches can be combined on one material.
 */
import { Color, type ColorRepresentation, type IUniform, type Material, MeshDepthMaterial, RGBADepthPacking, Vector2, Vector3 } from 'three';
import { HASH_GLSL, NOISE_GLSL } from './glsl';

interface Patch {
  key: string;
  uniforms: Record<string, IUniform>;
  /** Declarations in front of `main`. */
  vertexHead?: string;
  fragmentHead?: string;
  /** Code placed after a chunk: { begin_vertex: '…' }. */
  vertex?: Record<string, string>;
  fragment?: Record<string, string>;
}

const patches = new WeakMap<Material, Patch[]>();

const insert = (source: string, head: string | undefined, after: Record<string, string> = {}): string => {
  let out = source;
  for (const [chunk, code] of Object.entries(after)) {
    const include = `#include <${chunk}>`;
    if (!out.includes(include)) throw new Error(`This material's shader has no "${chunk}" step to patch.`);
    out = out.replace(include, `${include}\n${code}`);
  }
  return head ? out.replace('void main() {', `${head}\nvoid main() {`) : out;
};

const patchMaterial = (material: Material, patch: Patch): void => {
  const list = patches.get(material) ?? [];
  if (list.some((p) => p.key === patch.key)) throw new Error(`The material already has the "${patch.key}" patch.`);
  list.push(patch);
  patches.set(material, list);
  // Helpers shared by several patches may be declared only once.
  const helpers = HASH_GLSL + NOISE_GLSL;
  material.onBeforeCompile = (shader) => {
    for (const p of list) {
      Object.assign(shader.uniforms, p.uniforms);
      shader.vertexShader = insert(shader.vertexShader, p.vertexHead, p.vertex);
      shader.fragmentShader = insert(shader.fragmentShader, p.fragmentHead, p.fragment);
    }
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>\n${helpers}`);
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\n${helpers}`);
  };
  material.customProgramCacheKey = () => list.map((p) => p.key).join('+');
  material.needsUpdate = true;
};

// ───────────────────────────── Wind ─────────────────────────────

export interface WindParams {
  /** Seconds. */
  time: number;
  direction?: readonly [x: number, z: number];
  /** Bend of the tip in steady wind, as a fraction of the height. */
  strength?: number;
  /** Extra bend while a gust passes. */
  gust?: number;
  /** Size of a gust in world units, and how fast it travels. */
  gustSize?: number;
  gustSpeed?: number;
  /** Small fast movement of each plant. */
  flutter?: number;
}

export interface MaterialWind {
  setParams(params: WindParams): void;
  /** For `customDepthMaterial`, so that the shadow bends with the plant. */
  depthMaterial: MeshDepthMaterial;
}

const WIND_HEAD = /* glsl */ `
uniform float windTime;
uniform float windHeight;
uniform vec2 windDirection;
uniform vec4 windBend; // strength, gust, 1 / gust size, gust speed
uniform float windFlutter;`;

const WIND_BODY = /* glsl */ `
{
  mat4 toWorld = modelMatrix;
  #ifdef USE_INSTANCING
    toWorld = modelMatrix * instanceMatrix;
  #endif
  vec3 root = toWorld[3].xyz;
  float h = clamp(transformed.y / windHeight, 0.0, 1.0);
  float gust = fxNoise(vec3((root.xz - windDirection * windTime * windBend.w) * windBend.z, 3.7));
  float own = fxHash12(root.xz * 7.13);
  float bend = windBend.x + windBend.y * smoothstep(0.35, 0.85, gust);
  bend += windFlutter * sin(windTime * (5.0 + 3.0 * own) + own * 6.2832) * (0.35 + gust);
  float size = windHeight * length(toWorld[1].xyz);
  // Along a circle, so that a strong wind lays the plant down instead of stretching it.
  float angle = clamp(bend, -1.4, 1.4) * h;
  float reach = size * h;
  vec3 push = vec3(windDirection.x * sin(angle), cos(angle) - 1.0, windDirection.y * sin(angle)) * reach;
  transformed += inverse(mat3(toWorld)) * push;
}`;

/** Bends whatever stands on the ground of its own object space (+Y up, root at the origin), instanced or not. */
export const addWind = (material: Material, height: number): MaterialWind => {
  const uniforms = {
    windTime: { value: 0 },
    windHeight: { value: height },
    windDirection: { value: new Vector2(1, 0) },
    windBend: { value: [0.15, 0.6, 1 / 8, 4] },
    windFlutter: { value: 0.05 },
  };
  const patch: Patch = { key: 'fx-wind', uniforms, vertexHead: WIND_HEAD, vertex: { begin_vertex: WIND_BODY } };
  patchMaterial(material, patch);
  const depthMaterial = new MeshDepthMaterial({ depthPacking: RGBADepthPacking });
  patchMaterial(depthMaterial, patch);
  return {
    depthMaterial,
    setParams: (p) => {
      uniforms.windTime.value = p.time;
      uniforms.windDirection.value.set(...(p.direction ?? [1, 0])).normalize();
      uniforms.windBend.value = [p.strength ?? 0.15, p.gust ?? 0.6, 1 / (p.gustSize ?? 8), p.gustSpeed ?? 4];
      uniforms.windFlutter.value = p.flutter ?? 0.05;
    },
  };
};

// ───────────────────────────── Translucency ─────────────────────────────

export interface TranslucencyParams {
  /** Colour of the light that comes through. */
  color?: ColorRepresentation;
  strength?: number;
  /** Tightness of the glow around the light; higher is tighter. */
  power?: number;
  /** How much the surface bends the light: spreads the glow around edges. */
  distortion?: number;
}

/**
 * Light from behind shines through leaves, petals, wax, ears. An approximation for directional lights
 * (Barré-Brisebois and Bouchard, GDC 2011): no thickness is measured and no extra pass is drawn.
 */
export const addTranslucency = (material: Material): { setParams(params: TranslucencyParams): void } => {
  const uniforms = { throughColor: { value: new Color('#ffffff') }, throughShape: { value: new Vector3(1, 4, 0.4) } };
  patchMaterial(material, {
    key: 'fx-translucency',
    uniforms,
    fragmentHead: /* glsl */ `
uniform vec3 throughColor;
uniform vec3 throughShape; // strength, power, distortion`,
    fragment: {
      lights_fragment_end: /* glsl */ `
#if NUM_DIR_LIGHTS > 0
{
  DirectionalLight behind;
  #pragma unroll_loop_start
  for (int i = 0; i < NUM_DIR_LIGHTS; i++) {
    behind = directionalLights[i];
    vec3 bent = normalize(behind.direction + normal * throughShape.z);
    float glow = pow(saturate(dot(normalize(vViewPosition), -bent)), throughShape.y);
    float wrap = 0.25 * saturate(-dot(normal, behind.direction));
    reflectedLight.directDiffuse += RECIPROCAL_PI * behind.color * throughColor * throughShape.x * (glow + wrap);
  }
  #pragma unroll_loop_end
}
#endif`,
    },
  });
  return {
    setParams: (p) => {
      uniforms.throughColor.value.set(p.color ?? '#ffffff');
      uniforms.throughShape.value.set(p.strength ?? 1, p.power ?? 4, p.distortion ?? 0.4);
    },
  };
};

// ───────────────────────────── Procedural surface ─────────────────────────────

export interface NoiseSurfaceParams {
  /** The second colour; the first is the material's own. */
  color?: ColorRepresentation;
  /** Pattern repeats per unit of object space. */
  scale?: number;
  /** How much of the second colour appears, 0 to 1. */
  amount?: number;
  /** Depth of the relief in the lighting (no geometry changes). */
  relief?: number;
  /** Stretches the pattern, for wood, bark or strata. */
  stretch?: readonly [number, number, number];
}

/** Stone, soil, bark or wood without a picture file or UVs: two colours and relief from 3D noise. */
export const addNoiseSurface = (material: Material): { setParams(params: NoiseSurfaceParams): void } => {
  const uniforms = { patternColor: { value: new Color('#808080') }, patternScale: { value: new Vector3(1, 1, 1) }, patternShape: { value: new Vector2(0.5, 0.2) } };
  patchMaterial(material, {
    key: 'fx-noise-surface',
    uniforms,
    vertexHead: 'varying vec3 vPatternPosition;',
    vertex: { begin_vertex: 'vPatternPosition = position;' },
    fragmentHead: /* glsl */ `
varying vec3 vPatternPosition;
uniform vec3 patternColor;
uniform vec3 patternScale;
uniform vec2 patternShape; // amount, relief`,
    fragment: {
      color_fragment: /* glsl */ `
float patternValue = fxFbm(vPatternPosition * patternScale);
diffuseColor.rgb = mix(diffuseColor.rgb, patternColor, smoothstep(0.75 - 0.5 * patternShape.x, 0.95 - 0.5 * patternShape.x, patternValue + 0.12));`,
      normal_fragment_maps: /* glsl */ `
{
  // Relief from the screen-space slope of the pattern (Mikkelsen 2010), as Three.js does for bump maps.
  vec3 sx = dFdx(-vViewPosition);
  vec3 sy = dFdy(-vViewPosition);
  vec3 r1 = cross(sy, normal);
  vec3 r2 = cross(normal, sx);
  float det = dot(sx, r1);
  vec3 slope = sign(det) * (dFdx(patternValue) * r1 + dFdy(patternValue) * r2) * patternShape.y;
  normal = normalize(abs(det) * normal - slope);
}`,
    },
  });
  return {
    setParams: (p) => {
      const [x, y, z] = p.stretch ?? [1, 1, 1];
      uniforms.patternColor.value.set(p.color ?? '#808080');
      uniforms.patternScale.value.set(x, y, z).multiplyScalar(p.scale ?? 1);
      uniforms.patternShape.value.set(p.amount ?? 0.5, p.relief ?? 0.2);
    },
  };
};

// ───────────────────────────── Water ─────────────────────────────

export interface WaterWave {
  /** Direction of travel. */
  direction: readonly [x: number, z: number];
  /** Crest to crest, world units. */
  length: number;
  /** Mean level to crest. */
  height: number;
  /** 0 round, 1 as sharp as it gets before the crest folds over. */
  steepness?: number;
  /** Units per second. Default: the speed of a real wave of this length in deep water. */
  speed?: number;
}

export const MAX_WAVES = 6;
const TAU = Math.PI * 2;

const waveTerms = (waves: readonly WaterWave[]) =>
  waves.map((w) => {
    const size = Math.hypot(...w.direction) || 1;
    const k = TAU / w.length;
    const speed = w.speed ?? Math.sqrt(9.81 / k);
    // Sharpness is shared between the waves, so that their sum never folds over.
    const push = (w.steepness ?? 0.5) / (k * waves.length);
    return { dx: w.direction[0] / size, dz: w.direction[1] / size, k, height: w.height, push, omega: k * speed };
  });

/** Where the water that rests at (x, z) is at `time`: the same waves the shader draws. */
export const waterPoint = (waves: readonly WaterWave[], x: number, z: number, time: number): [number, number, number] => {
  const p: [number, number, number] = [x, 0, z];
  for (const w of waveTerms(waves)) {
    const phase = w.k * (w.dx * x + w.dz * z) - w.omega * time;
    p[0] += w.dx * w.push * Math.cos(phase);
    p[1] += w.height * Math.sin(phase);
    p[2] += w.dz * w.push * Math.cos(phase);
  }
  return p;
};

/** Height of the surface above the point (x, z), for a boat or a leaf that floats there. */
export const waterHeight = (waves: readonly WaterWave[], x: number, z: number, time: number): number => {
  let [rx, rz] = [x, z];
  let y = 0;
  // The waves also push water sideways: find the resting point that ends up above (x, z).
  for (let i = 0; i < 6; i++) {
    const [px, py, pz] = waterPoint(waves, rx, rz, time);
    rx += x - px;
    rz += z - pz;
    y = py;
  }
  return y;
};

export interface WaterParams {
  time: number;
  waves: readonly WaterWave[];
  /** Colour looking straight down; the material's own colour is the crest. */
  deepColor?: ColorRepresentation;
  /** What the water mirrors at a flat angle. */
  skyColor?: ColorRepresentation;
  foamColor?: ColorRepresentation;
  /** 0 none, 1 a lot. */
  foam?: number;
  /** Small ripples in the lighting. */
  ripples?: number;
}

/** Waves, foam and a flat-angle sky colour for a finely divided plane lying in XZ (rotate the geometry, not the mesh). */
export const addWater = (material: Material): { setParams(params: WaterParams): void } => {
  const uniforms = {
    waterTime: { value: 0 },
    waterA: { value: Array.from({ length: MAX_WAVES }, () => [0, 0, 0, 0]).flat() },
    waterB: { value: Array.from({ length: MAX_WAVES }, () => [0, 0]).flat() },
    waterDeep: { value: new Color() },
    waterSky: { value: new Color() },
    waterFoam: { value: new Color() },
    waterShape: { value: new Vector3(0, 0, 1) },
  };
  patchMaterial(material, {
    key: 'fx-water',
    uniforms,
    vertexHead: /* glsl */ `
uniform float waterTime;
uniform vec4 waterA[${MAX_WAVES}]; // direction x, direction z, k, height
uniform vec2 waterB[${MAX_WAVES}]; // sideways push, omega
varying vec3 vWaterRest;
varying vec2 vWaterCrest;`,
    vertex: {
      beginnormal_vertex: /* glsl */ `
vec3 waterShift = vec3(0.0);
{
  vec3 across = vec3(1.0, 0.0, 0.0);
  vec3 along = vec3(0.0, 0.0, 1.0);
  float squeeze = 0.0;
  for (int i = 0; i < ${MAX_WAVES}; i++) {
    vec4 a = waterA[i];
    float phase = a.z * dot(a.xy, position.xz) - waterB[i].y * waterTime;
    float s = sin(phase);
    float c = cos(phase);
    waterShift += vec3(a.x * waterB[i].x * c, a.w * s, a.y * waterB[i].x * c);
    float side = -waterB[i].x * a.z * s;
    float rise = a.w * a.z * c;
    across += vec3(a.x * a.x * side, a.x * rise, a.x * a.y * side);
    along += vec3(a.x * a.y * side, a.y * rise, a.y * a.y * side);
    squeeze -= side;
  }
  objectNormal = normalize(cross(along, across));
  vWaterCrest = vec2(waterShift.y, squeeze);
}`,
      begin_vertex: 'transformed += waterShift; vWaterRest = position;',
    },
    fragmentHead: /* glsl */ `
uniform float waterTime;
uniform vec3 waterDeep;
uniform vec3 waterSky;
uniform vec3 waterFoam;
uniform vec3 waterShape; // foam, ripples, total wave height
varying vec3 vWaterRest;
varying vec2 vWaterCrest;`,
    fragment: {
      normal_fragment_maps: /* glsl */ `
float waterFoamAmount;
{
  vec2 p = vWaterRest.xz;
  float fade = exp(-length(vViewPosition) * 0.03);
  vec3 q = vec3(p * 2.3, waterTime * 0.9);
  float e = 0.15;
  float n0 = fxNoise(q) + 0.5 * fxNoise(q * 2.7);
  float nx = fxNoise(q + vec3(e, 0.0, 0.0)) + 0.5 * fxNoise((q + vec3(e, 0.0, 0.0)) * 2.7);
  float nz = fxNoise(q + vec3(0.0, e, 0.0)) + 0.5 * fxNoise((q + vec3(0.0, e, 0.0)) * 2.7);
  vec3 ripple = vec3(n0 - nx, 0.0, n0 - nz) / e * waterShape.y * fade;
  normal = normalize(normal + (viewMatrix * vec4(ripple, 0.0)).xyz);
  float lace = fxFbm(vec3(p * 1.7, waterTime * 0.35));
  float crest = 0.5 + 0.5 * vWaterCrest.x / max(waterShape.z, 1e-3);
  waterFoamAmount = waterShape.x * smoothstep(0.7, 0.95, crest * 0.6 + lace * 0.6);
  float facing = saturate(dot(normal, normalize(vViewPosition)));
  float mirror = 0.02 + 0.98 * pow(1.0 - facing, 5.0);
  diffuseColor.rgb = mix(waterDeep, diffuseColor.rgb, saturate(crest * 0.8 + 0.2 * (1.0 - facing)));
  diffuseColor.rgb = mix(diffuseColor.rgb, waterFoam, waterFoamAmount);
  diffuseColor.rgb *= 1.0 - mirror;
  totalEmissiveRadiance += waterSky * mirror * (1.0 - waterFoamAmount);
}`,
    },
  });
  return {
    setParams: (p) => {
      if (p.waves.length > MAX_WAVES) throw new Error(`Water takes at most ${MAX_WAVES} waves, got ${p.waves.length}.`);
      const terms = waveTerms(p.waves);
      uniforms.waterTime.value = p.time;
      uniforms.waterA.value = Array.from({ length: MAX_WAVES }, (_, i) => (terms[i] ? [terms[i].dx, terms[i].dz, terms[i].k, terms[i].height] : [0, 0, 0, 0])).flat();
      uniforms.waterB.value = Array.from({ length: MAX_WAVES }, (_, i) => (terms[i] ? [terms[i].push, terms[i].omega] : [0, 0])).flat();
      uniforms.waterDeep.value.set(p.deepColor ?? '#20303a');
      uniforms.waterSky.value.set(p.skyColor ?? '#aab6c2');
      uniforms.waterFoam.value.set(p.foamColor ?? '#ffffff');
      uniforms.waterShape.value.set(p.foam ?? 0.6, p.ripples ?? 0.15, p.waves.reduce((sum, w) => sum + w.height, 0));
    },
  };
};
