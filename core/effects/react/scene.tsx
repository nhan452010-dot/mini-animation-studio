/** Scene elements: grass, water, cloth, falling sheets, drifting particles, sky and soft sunlight. */
import React, { useEffect, useLayoutEffect, useMemo } from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Color,
  type ColorRepresentation,
  DoubleSide,
  InstancedMesh,
  Matrix4,
  MeshStandardMaterial,
  NormalBlending,
  PlaneGeometry,
  Quaternion,
  ShaderMaterial,
  Sphere,
  UniformsLib,
  UniformsUtils,
  Vector3,
} from 'three';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { createRandom, type Seed } from '../../animation/random';
import { type ClothOptions, createCloth } from '../cloth';
import { HASH_GLSL, NOISE_GLSL } from '../glsl';
import { addTranslucency, addWater, addWind, type WaterParams, type WindParams } from '../materials';
import type { Triple } from '../post';

const useSeconds = (): number => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return frame / fps;
};

// ───────────────────────────── Grass ─────────────────────────────

export interface GrassProps extends Omit<WindParams, 'time'> {
  count?: number;
  /** Blades stand in a rectangle of this size around the origin of the group. */
  area?: readonly [x: number, z: number];
  bladeHeight?: number;
  bladeWidth?: number;
  rootColor?: ColorRepresentation;
  tipColor?: ColorRepresentation;
  /** Light shining through the blades from behind, 0 to 1. */
  translucency?: number;
  seed?: Seed;
  /** Height of the ground, or null where nothing grows. */
  ground?: (x: number, z: number) => number | null;
  castShadow?: boolean;
}

const bladeGeometry = (height: number, width: number, rootColor: ColorRepresentation, tipColor: ColorRepresentation): BufferGeometry => {
  const levels = 4;
  const position: number[] = [];
  const normal: number[] = [];
  const color: number[] = [];
  const index: number[] = [];
  const [root, tip] = [new Color(rootColor), new Color(tipColor)];
  for (let i = 0; i < levels; i++) {
    const h = i / levels;
    const half = (width / 2) * (1 - h ** 1.6);
    const c = root.clone().lerp(tip, h);
    for (const side of [-1, 1]) {
      position.push(side * half, h * height, 0.12 * height * h * h);
      // Mostly upwards: a field of blades is lit like the ground it covers, without glitter.
      normal.push(side * 0.35, 0.9, 0.25);
      color.push(c.r, c.g, c.b);
    }
    if (i < levels - 1) index.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2);
  }
  position.push(0, height, 0.12 * height);
  normal.push(0, 0.9, 0.25);
  color.push(tip.r, tip.g, tip.b);
  index.push(2 * levels - 2, 2 * levels - 1, 2 * levels);
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(new Float32Array(position), 3));
  geometry.setAttribute('normal', new BufferAttribute(new Float32Array(normal), 3));
  geometry.setAttribute('color', new BufferAttribute(new Float32Array(color), 3));
  geometry.setIndex(index);
  geometry.computeBoundingSphere();
  return geometry;
};

/** Instanced blades that bend in travelling gusts. */
export const Grass: React.FC<GrassProps> = ({
  count = 20000,
  area = [20, 20],
  bladeHeight = 0.6,
  bladeWidth = 0.05,
  rootColor = '#3c4048',
  tipColor = '#b4bac4',
  translucency = 0.3,
  seed = 'grass',
  ground,
  castShadow = false,
  ...wind
}) => {
  const time = useSeconds();
  const built = useMemo(() => {
    const random = createRandom(seed);
    const material = new MeshStandardMaterial({ vertexColors: true, side: DoubleSide, roughness: 0.9 });
    const bend = addWind(material, bladeHeight);
    addTranslucency(material).setParams({ color: tipColor, strength: translucency, power: 3 });
    const mesh = new InstancedMesh(bladeGeometry(bladeHeight, bladeWidth, rootColor, tipColor), material, count);
    const matrix = new Matrix4();
    const turn = new Quaternion();
    const up = new Vector3(0, 1, 0);
    let used = 0;
    for (let i = 0; i < count; i++) {
      const [x, z] = [(random.next() - 0.5) * area[0], (random.next() - 0.5) * area[1]];
      const [angle, size] = [random.next() * Math.PI * 2, 0.6 + 0.7 * random.next()];
      const y = ground ? ground(x, z) : 0;
      if (y === null) continue;
      turn.setFromAxisAngle(up, angle);
      mesh.setMatrixAt(used++, matrix.compose(new Vector3(x, y, z), turn, new Vector3(size, size, size)));
    }
    mesh.count = used;
    mesh.customDepthMaterial = bend.depthMaterial;
    mesh.receiveShadow = true;
    mesh.computeBoundingSphere();
    return { mesh, material, bend };
    // The ground function is read when the field is planted; give the component a key to plant it again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [count, area[0], area[1], bladeHeight, bladeWidth, rootColor, tipColor, translucency, seed]);
  useLayoutEffect(() => {
    built.bend.setParams({ ...wind, time });
    built.mesh.castShadow = castShadow;
  });
  useEffect(
    () => () => {
      built.mesh.geometry.dispose();
      built.mesh.dispose();
      built.material.dispose();
      built.bend.depthMaterial.dispose();
    },
    [built],
  );
  return <primitive object={built.mesh} />;
};

// ───────────────────────────── Water ─────────────────────────────

export interface WaterSurfaceProps extends Omit<WaterParams, 'time'> {
  size: readonly [x: number, z: number];
  /** Squares along x and z. A wave needs about eight squares per length to look round. */
  segments?: readonly [x: number, z: number];
  color?: ColorRepresentation;
  roughness?: number;
}

/** Open water with rolling waves. `waterHeight(waves, x, z, time)` gives the level for things that float. */
export const WaterSurface: React.FC<WaterSurfaceProps> = ({ size, segments = [160, 160], color = '#6f8794', roughness = 0.18, ...params }) => {
  const time = useSeconds();
  const [sx, sz, nx, nz] = [...size, ...segments];
  const built = useMemo(() => {
    const geometry = new PlaneGeometry(sx, sz, nx, nz).rotateX(-Math.PI / 2);
    const material = new MeshStandardMaterial();
    return { geometry, material, water: addWater(material) };
  }, [sx, sz, nx, nz]);
  useLayoutEffect(() => {
    built.material.color.set(color);
    built.material.roughness = roughness;
    built.water.setParams({ ...params, time });
  });
  useEffect(
    () => () => {
      built.geometry.dispose();
      built.material.dispose();
    },
    [built],
  );
  return <mesh geometry={built.geometry} material={built.material} receiveShadow frustumCulled={false} />;
};

// ───────────────────────────── Cloth ─────────────────────────────

/** A simulated cloth. Give it one `options` object that stays the same (`useMemo` or a constant). */
export const ClothMesh: React.FC<{ options: ClothOptions; children?: React.ReactNode }> = ({ options, children }) => {
  const time = useSeconds();
  const cloth = useMemo(() => createCloth(options), [options]);
  const geometry = useMemo(() => {
    const plane = new PlaneGeometry(1, 1, cloth.columns, cloth.rows);
    plane.boundingSphere = new Sphere(new Vector3(), Infinity);
    return plane;
  }, [cloth]);
  useLayoutEffect(() => {
    const position = geometry.getAttribute('position') as BufferAttribute;
    position.array.set(cloth.positionsAt(time));
    position.needsUpdate = true;
    geometry.computeVertexNormals();
  }, [cloth, geometry, time]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  return (
    <mesh geometry={geometry} castShadow receiveShadow frustumCulled={false}>
      {children ?? <meshStandardMaterial color="#c9ced6" roughness={0.85} side={DoubleSide} />}
    </mesh>
  );
};

// ───────────────────────────── Falling sheet ─────────────────────────────

export interface FallingSheetProps {
  /** Its UVs lead: v = 1 is where the water leaves, v = 0 where it lands. */
  geometry: BufferGeometry;
  color?: ColorRepresentation;
  streakColor?: ColorRepresentation;
  /** Sheet heights per second at the top; it speeds up on the way down. */
  speed?: number;
  /** Streaks across the width. */
  streaks?: number;
  opacity?: number;
}

/** Falling water, sand or light: streaks that run down a surface, stretch, and break up at the edges. */
export const FallingSheet: React.FC<FallingSheetProps> = ({ geometry, color = '#8b98a4', streakColor = '#ffffff', speed = 0.5, streaks = 14, opacity = 0.95 }) => {
  const time = useSeconds();
  const material = useMemo(
    () =>
      new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        side: DoubleSide,
        fog: true,
        uniforms: UniformsUtils.merge([
          UniformsLib.fog,
          { sheetTime: { value: 0 }, sheetColor: { value: new Color() }, sheetStreak: { value: new Color() }, sheetShape: { value: new Vector3() } },
        ]),
        vertexShader: /* glsl */ `
#include <common>
#include <fog_pars_vertex>
varying vec2 vSheet;
void main() {
  vSheet = uv;
  #include <begin_vertex>
  #include <project_vertex>
  #include <fog_vertex>
}`,
        fragmentShader: /* glsl */ `
#include <common>
#include <fog_pars_fragment>
${HASH_GLSL}
${NOISE_GLSL}
uniform float sheetTime;
uniform vec3 sheetColor;
uniform vec3 sheetStreak;
uniform vec3 sheetShape; // speed, streaks, opacity
varying vec2 vSheet;
void main() {
  // Falling bodies cover the first quarter of the way in half the time.
  float fallen = sqrt(1.0 - vSheet.y);
  float run = fallen * 2.2 - sheetTime * sheetShape.x;
  float wide = fxFbm(vec3(vSheet.x * sheetShape.y * 0.35, run * 1.3, 1.7));
  float fine = fxFbm(vec3(vSheet.x * sheetShape.y + wide, run * 2.6, 9.1));
  float streak = smoothstep(0.42, 0.78, fine * 0.7 + wide * 0.45);
  float edge = min(vSheet.x, 1.0 - vSheet.x) * 2.0;
  float cover = smoothstep(0.0, 0.22, edge - 0.35 * fallen * (1.0 - fine));
  float torn = mix(1.0, smoothstep(0.25, 0.6, fine + 0.25), fallen * fallen);
  float landing = smoothstep(0.0, 0.08, vSheet.y);
  gl_FragColor = vec4(mix(sheetColor, sheetStreak, streak), sheetShape.z * cover * torn * landing);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`,
      }),
    [],
  );
  useLayoutEffect(() => {
    material.uniforms.sheetTime.value = time;
    material.uniforms.sheetColor.value.set(color);
    material.uniforms.sheetStreak.value.set(streakColor);
    material.uniforms.sheetShape.value.set(speed, streaks, opacity);
  });
  useEffect(() => () => material.dispose(), [material]);
  return <mesh geometry={geometry} material={material} />;
};

// ───────────────────────────── Drifting particles ─────────────────────────────

export interface DriftingParticlesProps {
  count?: number;
  /** Size of the box they fill around the origin of the group. */
  box?: Triple;
  /** Particle diameter in world units; each one varies around it. */
  size?: number;
  color?: ColorRepresentation;
  opacity?: number;
  /** Common movement, units per second: wind for dust, down for snow, up for embers. */
  velocity?: Triple;
  /** Width of each particle's own wandering. */
  wander?: number;
  /** 0 steady light, 1 fully twinkling. */
  twinkle?: number;
  glow?: boolean;
  seed?: Seed;
}

/** Dust, snow, pollen, embers: thousands of points moved in the shader, with no state between frames. */
export const DriftingParticles: React.FC<DriftingParticlesProps> = ({
  count = 1500,
  box = [12, 8, 12],
  size = 0.06,
  color = '#ffffff',
  opacity = 0.8,
  velocity = [0.3, -0.1, 0],
  wander = 0.4,
  twinkle = 0.3,
  glow = false,
  seed = 'particles',
}) => {
  const time = useSeconds();
  const geometry = useMemo(() => {
    const random = createRandom(seed);
    const fill = (items: number) => Float32Array.from({ length: count * items }, () => random.next());
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(fill(3), 3));
    g.setAttribute('own', new BufferAttribute(fill(4), 4));
    g.boundingSphere = new Sphere(new Vector3(), Infinity);
    return g;
  }, [count, seed]);
  const material = useMemo(
    () =>
      new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: glow ? AdditiveBlending : NormalBlending,
        uniforms: {
          driftTime: { value: 0 },
          driftBox: { value: new Vector3() },
          driftVelocity: { value: new Vector3() },
          driftColor: { value: new Color() },
          driftShape: { value: [0, 0, 0, 0] },
          driftPixels: { value: 1 },
        },
        vertexShader: /* glsl */ `
uniform float driftTime;
uniform vec3 driftBox;
uniform vec3 driftVelocity;
uniform vec4 driftShape; // size, wander, twinkle, opacity
uniform float driftPixels;
attribute vec4 own;
varying float vLight;
void main() {
  vec3 at = position * driftBox + driftVelocity * (0.6 + 0.8 * own.x) * driftTime;
  at += driftShape.y * vec3(sin(driftTime * (0.5 + own.y) + own.x * 6.28), sin(driftTime * (0.4 + own.z) + own.y * 6.28), cos(driftTime * (0.6 + own.x) + own.z * 6.28));
  // A particle that leaves the box comes back on the other side, invisible at the border.
  vec3 cell = fract(at / driftBox);
  vec3 border = smoothstep(vec3(0.0), vec3(0.12), min(cell, 1.0 - cell));
  vec4 view = modelViewMatrix * vec4((cell - 0.5) * driftBox, 1.0);
  gl_Position = projectionMatrix * view;
  float diameter = driftShape.x * (0.5 + own.w) * projectionMatrix[1][1] * driftPixels * 0.5 / max(-view.z, 1e-3);
  // Smaller than two pixels it gets fainter instead of smaller, so it does not flicker.
  gl_PointSize = max(diameter, 2.0);
  float shrink = min(1.0, diameter / 2.0);
  float twinkling = 1.0 - driftShape.z * (0.5 + 0.5 * sin(driftTime * (1.5 + 2.0 * own.y) + own.z * 6.28));
  vLight = driftShape.w * border.x * border.y * border.z * shrink * shrink * twinkling;
}`,
        fragmentShader: /* glsl */ `
uniform vec3 driftColor;
varying float vLight;
void main() {
  float r = length(gl_PointCoord - 0.5) * 2.0;
  float soft = smoothstep(1.0, 0.1, r);
  gl_FragColor = vec4(driftColor, vLight * soft);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`,
      }),
    [glow],
  );
  useLayoutEffect(() => {
    const u = material.uniforms;
    u.driftTime.value = time;
    u.driftBox.value.set(...box);
    u.driftVelocity.value.set(...velocity);
    u.driftColor.value.set(color);
    u.driftShape.value = [size, wander, twinkle, opacity];
  });
  useEffect(() => () => geometry.dispose(), [geometry]);
  useEffect(() => () => material.dispose(), [material]);
  return (
    <points
      geometry={geometry}
      material={material}
      onBeforeRender={(renderer) => {
        // Height of what is being drawn into, so that a half-size preview shows the same picture.
        material.uniforms.driftPixels.value = renderer.getRenderTarget()?.height ?? renderer.domElement.height;
        material.uniformsNeedUpdate = true;
      }}
    />
  );
};

// ───────────────────────────── Sky and sun ─────────────────────────────

export interface DaylightSkyProps {
  sunDirection: Triple;
  /** Haze: 1 very clear, 10 murky. */
  turbidity?: number;
  /** Strength of the blue scattering. */
  rayleigh?: number;
  mieCoefficient?: number;
  mieDirectionalG?: number;
  /** Radius of the dome; keep it inside the camera's far limit. */
  radius?: number;
}

/** The analytic daylight model of Preetham et al., as it comes with Three.js, without its clouds. */
export const DaylightSky: React.FC<DaylightSkyProps> = ({ sunDirection, turbidity = 3, rayleigh = 1.2, mieCoefficient = 0.005, mieDirectionalG = 0.8, radius = 400 }) => {
  const sky = useMemo(() => new Sky(), []);
  useLayoutEffect(() => {
    const u = sky.material.uniforms;
    sky.scale.setScalar(radius);
    u.sunPosition.value.set(...sunDirection);
    u.turbidity.value = turbidity;
    u.rayleigh.value = rayleigh;
    u.mieCoefficient.value = mieCoefficient;
    u.mieDirectionalG.value = mieDirectionalG;
    u.cloudCoverage.value = 0;
    u.cloudDensity.value = 0;
  });
  useEffect(
    () => () => {
      sky.geometry.dispose();
      sky.material.dispose();
    },
    [sky],
  );
  return <primitive object={sky} />;
};

export interface SoftSunProps {
  /** Direction from the scene towards the sun. */
  direction: Triple;
  color?: ColorRepresentation;
  intensity?: number;
  /** Apparent radius of the light in degrees; the real sun has 0.27. Wider gives softer shadows. */
  radius?: number;
  /** Lights that share the work, each with its own shadow map. At most 12 on a GPU with 16 textures. */
  samples?: number;
  /** Half the width of the area with shadows. */
  extent?: number;
  mapSize?: number;
}

/** Sunlight from a disc instead of a point: shadows are sharp at the foot and soft further away. */
export const SoftSun: React.FC<SoftSunProps> = ({ direction, color = '#ffffff', intensity = 3, radius = 2, samples = 6, extent = 12, mapSize = 1024 }) => {
  const lights = useMemo(() => {
    const towards = new Vector3(...direction).normalize();
    const side = new Vector3(0, 1, 0).cross(towards);
    if (side.lengthSq() < 1e-6) side.set(1, 0, 0);
    side.normalize();
    const other = towards.clone().cross(side);
    const spread = Math.tan((radius * Math.PI) / 180);
    return Array.from({ length: samples }, (_, i) => {
      const r = spread * Math.sqrt((i + 0.5) / samples);
      const angle = i * 2.39996323;
      return towards
        .clone()
        .addScaledVector(side, r * Math.cos(angle))
        .addScaledVector(other, r * Math.sin(angle))
        .normalize()
        .multiplyScalar(extent * 3);
    });
  }, [direction[0], direction[1], direction[2], radius, samples, extent]);
  return (
    <>
      {lights.map((position, i) => (
        <directionalLight key={i} position={position} color={color} intensity={intensity / samples} castShadow shadow-mapSize={[mapSize, mapSize]} shadow-bias={-0.0004} shadow-normalBias={0.03}>
          <orthographicCamera attach="shadow-camera" args={[-extent, extent, extent, -extent, 0.1, extent * 6]} />
        </directionalLight>
      ))}
    </>
  );
};
