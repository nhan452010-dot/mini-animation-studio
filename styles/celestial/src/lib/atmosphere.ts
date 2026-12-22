import * as THREE from "three";
import { ATMOSPHERE_FUNCS_GLSL, ATMOSPHERE_UNIFORMS_GLSL } from "../shaders/atmosphere.glsl";
import { NOISE_GLSL } from "../shaders/noise.glsl";

export type AtmosphereUniforms = {
  uSunDir: { value: THREE.Vector3 };
  uSunColor: { value: THREE.Color };
  uFogNear: { value: THREE.Color };
  uFogFar: { value: THREE.Color };
  uFogSun: { value: THREE.Color };
  uFogDensity: { value: number };
  uFogHeightFalloff: { value: number };
  uFogBaseHeight: { value: number };
  uFogFarDistance: { value: number };
  uFogStrength: { value: number };
  uRimColor: { value: THREE.Color };
  uRimStrength: { value: number };
  uTime: { value: number };
  uSunIntensity: { value: number };
  uAmbientSky: { value: THREE.Color };
  uAmbientGround: { value: THREE.Color };
  uAmbientIntensity: { value: number };
  uCloudShadow: { value: number };
  uCloudShadowScale: { value: number };
  uCloudShadowCoverage: { value: number };
  uCloudShadowDrift: { value: THREE.Vector2 };
  uCloudShadowOffset: { value: THREE.Vector2 };
};

export const createAtmosphereUniforms = (): AtmosphereUniforms => ({
  uSunDir: { value: new THREE.Vector3(0, 0.2, -1).normalize() },
  uSunColor: { value: new THREE.Color("#ffffff") },
  uFogNear: { value: new THREE.Color("#ffffff") },
  uFogFar: { value: new THREE.Color("#ffffff") },
  uFogSun: { value: new THREE.Color("#ffffff") },
  uFogDensity: { value: 0.01 },
  uFogHeightFalloff: { value: 0.05 },
  uFogBaseHeight: { value: 0 },
  uFogFarDistance: { value: 400 },
  uFogStrength: { value: 1 },
  uRimColor: { value: new THREE.Color("#ffffff") },
  uRimStrength: { value: 0.5 },
  uTime: { value: 0 },
  uSunIntensity: { value: 3 },
  uAmbientSky: { value: new THREE.Color("#ffffff") },
  uAmbientGround: { value: new THREE.Color("#888888") },
  uAmbientIntensity: { value: 1 },
  uCloudShadow: { value: 0 },
  uCloudShadowScale: { value: 0.02 },
  uCloudShadowCoverage: { value: 0.1 },
  uCloudShadowDrift: { value: new THREE.Vector2(0.6, 0.2) },
  uCloudShadowOffset: { value: new THREE.Vector2(0, 0) },
});

/** Azimuth 0° points toward -Z (default camera view direction), +90° toward +X. */
export const sunDirection = (elevationDeg: number, azimuthDeg: number) => {
  const el = THREE.MathUtils.degToRad(elevationDeg);
  const az = THREE.MathUtils.degToRad(azimuthDeg);
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)).normalize();
};

/** Shared GLSL header for custom CELESTIAL ShaderMaterials. */
export const CELESTIAL_FRAGMENT_HEADER = NOISE_GLSL + ATMOSPHERE_UNIFORMS_GLSL + ATMOSPHERE_FUNCS_GLSL;
export const CELESTIAL_VERTEX_HEADER = NOISE_GLSL + ATMOSPHERE_UNIFORMS_GLSL;

/**
 * Injects CELESTIAL aerial perspective + back-lit rim light into a built-in three.js material
 * (MeshStandardMaterial / MeshPhysicalMaterial / MeshLambertMaterial).
 * Uniform objects are shared by reference, so animating the atmosphere updates every patched material.
 */
export type MaterialHooks = {
  /** Extra uniforms merged into the program (keep references stable). */
  uniforms?: Record<string, { value: unknown }>;
  vertexHead?: string;
  /** Runs right after #include <begin_vertex>; may modify `transformed` (local space). */
  beginVertex?: string;
  /** Runs right after #include <beginnormal_vertex>; may modify `objectNormal`. */
  beginNormal?: string;
  fragmentHead?: string;
  /**
   * Runs right after #include <normal_fragment_maps> (lit materials only); may modify the view-space
   * `normal` used for lighting, e.g. for procedural bump detail.
   */
  fragmentNormal?: string;
  /** Runs before rim/fog; may modify gl_FragColor. */
  fragmentFinal?: string;
};

export const patchCelestialMaterial = <M extends THREE.Material>(
  mat: M,
  atmo: AtmosphereUniforms,
  opts: { rim?: number; fog?: number; key?: string; hooks?: MaterialHooks; cloudShadow?: boolean } = {},
): M => {
  const rimScale = { value: opts.rim ?? 1 };
  const fogScale = { value: opts.fog ?? 1 };
  const hooks = opts.hooks ?? {};
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, atmo, { uRimScale: rimScale, uFogScale: fogScale }, hooks.uniforms ?? {});
    shader.vertexShader = shader.vertexShader
      .replace(
        "#include <common>",
        `#include <common>
        varying vec3 vCWorldPos;
        varying vec3 vCWorldNormal;
        ${hooks.vertexHead ? NOISE_GLSL + ATMOSPHERE_UNIFORMS_GLSL + hooks.vertexHead : ""}`,
      )
      .replace("#include <beginnormal_vertex>", `#include <beginnormal_vertex>\n${hooks.beginNormal ?? ""}`)
      .replace("#include <begin_vertex>", `#include <begin_vertex>\n${hooks.beginVertex ?? ""}`)
      .replace(
        "#include <fog_vertex>",
        `#include <fog_vertex>
        {
          vec4 cwp = vec4(transformed, 1.0);
          #ifdef USE_INSTANCING
            cwp = instanceMatrix * cwp;
          #endif
          cwp = modelMatrix * cwp;
          vCWorldPos = cwp.xyz;
          vCWorldNormal = normalize((vec4(transformedNormal, 0.0) * viewMatrix).xyz);
        }`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
        varying vec3 vCWorldPos;
        varying vec3 vCWorldNormal;
        uniform float uRimScale;
        uniform float uFogScale;
        ${NOISE_GLSL}
        ${ATMOSPHERE_UNIFORMS_GLSL}
        ${ATMOSPHERE_FUNCS_GLSL}
        ${hooks.fragmentHead ?? ""}`,
      )
      .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>\n${hooks.fragmentNormal ?? ""}`)
      .replace(
        "#include <fog_fragment>",
        `#include <fog_fragment>
        ${hooks.fragmentFinal ?? ""}
        ${opts.cloudShadow ? "gl_FragColor.rgb *= celestialCloudShadow(vCWorldPos);" : ""}
        {
          vec3 cN = normalize(vCWorldNormal) * (gl_FrontFacing ? 1.0 : -1.0);
          gl_FragColor.rgb += celestialRim(cN, vCWorldPos) * uRimScale * gl_FragColor.a;
          vec3 fogged = applyCelestialAtmosphere(gl_FragColor.rgb, vCWorldPos);
          gl_FragColor.rgb = mix(gl_FragColor.rgb, fogged, uFogScale);
        }`,
      );
  };
  mat.customProgramCacheKey = () => `celestial-${opts.key ?? "std"}${opts.cloudShadow ? "-cs" : ""}`;
  (mat as unknown as { userData: Record<string, unknown> }).userData.celestial = { rimScale, fogScale };
  return mat;
};

export const linearColor = (hex: string) => new THREE.Color(hex);
