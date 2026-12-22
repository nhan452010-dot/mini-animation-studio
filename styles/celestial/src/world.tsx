import React, { createContext, useContext, useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";
import { AtmosphereUniforms, createAtmosphereUniforms, sunDirection } from "./lib/atmosphere";
import { useSceneTime } from "./lib/time";
import { getLighting, getWorld, LightingKey, LightingTokens, WorldKey, WorldTokens } from "./tokens";
import { useStable } from "./lib/useStable";

export type SkyOverride = Partial<WorldTokens["sky"]>;

export type WorldOverrides = {
  sunElevation?: number;
  sunAzimuth?: number;
  sunIntensity?: number;
  sunColor?: string;
  ambientIntensity?: number;
  ambientSky?: string;
  ambientGround?: string;
  fogDensity?: number;
  fogHeightFalloff?: number;
  fogBaseHeight?: number;
  fogFarDistance?: number;
  fogNear?: string;
  fogFar?: string;
  fogSun?: string;
  fogStrength?: number;
  rimColor?: string;
  rimStrength?: number;
  sky?: SkyOverride;
  /** Drifting cloud shadows on materials patched with cloudShadow: true (terrain, grass). */
  cloudShadow?: { strength: number; scale?: number; coverage?: number; drift?: [number, number]; offset?: [number, number] };
};

type CelestialCtx = {
  atmo: AtmosphereUniforms;
  world: WorldTokens;
  lighting: LightingTokens;
  overrides: WorldOverrides;
  time: number;
  sunDir: THREE.Vector3;
};

const Ctx = createContext<CelestialCtx | null>(null);

export const useCelestial = () => {
  const c = useContext(Ctx);
  if (!c) throw new Error("useCelestial must be used inside <CelestialWorld>");
  return c;
};

export type CelestialWorldProps = {
  world: WorldKey;
  lighting?: LightingKey;
  overrides?: WorldOverrides;
  /** Centre + half-size of the sun shadow frustum (keep tight for soft, stable shadows). */
  shadowFocus?: [number, number, number];
  shadowExtent?: number;
  shadowMapSize?: number;
  /** Pushes the shadow lookup off the surface (metres). Raise it for wide frusta with a low sun. */
  shadowNormalBias?: number;
  shadows?: boolean;
  timeOffset?: number;
  children?: React.ReactNode;
};

export const CelestialWorld: React.FC<CelestialWorldProps> = ({
  world: worldKey,
  lighting: lightingKey,
  overrides = {},
  shadowFocus: shadowFocusProp = [0, 0, 0],
  shadowExtent = 12,
  shadowMapSize = 2048,
  shadowNormalBias = 0.03,
  shadows = true,
  timeOffset = 0,
  children,
}) => {
  const shadowFocus = useStable(shadowFocusProp);
  const world = getWorld(worldKey);
  const lighting = getLighting(lightingKey ?? (world.light.preset as LightingKey));
  const time = useSceneTime(timeOffset);
  const atmo = useMemo(() => createAtmosphereUniforms(), []);
  const { gl } = useThree();

  const el = overrides.sunElevation ?? lighting.sun.elevationDeg;
  const az = overrides.sunAzimuth ?? lighting.sun.azimuthDeg;
  const sunDir = useMemo(() => sunDirection(el, az), [el, az]);

  // Atmosphere uniforms are written during render (not in an effect) so child components that read
  // them in their own layout effects already see this frame's values (children's effects run first).
  {
    atmo.uSunDir.value.copy(sunDir);
    atmo.uSunColor.value.set(overrides.sunColor ?? lighting.sun.color);
    atmo.uFogNear.value.set(overrides.fogNear ?? world.fog.near);
    atmo.uFogFar.value.set(overrides.fogFar ?? world.fog.far);
    atmo.uFogSun.value.set(overrides.fogSun ?? world.fog.sunward);
    atmo.uFogDensity.value = overrides.fogDensity ?? world.fog.density;
    atmo.uFogHeightFalloff.value = overrides.fogHeightFalloff ?? world.fog.heightFalloff;
    atmo.uFogBaseHeight.value = overrides.fogBaseHeight ?? 0;
    atmo.uFogFarDistance.value = overrides.fogFarDistance ?? 420;
    atmo.uFogStrength.value = overrides.fogStrength ?? 1;
    atmo.uRimColor.value.set(overrides.rimColor ?? lighting.rim.color);
    atmo.uRimStrength.value = overrides.rimStrength ?? lighting.rim.strength;
    atmo.uTime.value = time;
    atmo.uSunIntensity.value = overrides.sunIntensity ?? lighting.sun.intensity;
    atmo.uAmbientSky.value.set(overrides.ambientSky ?? lighting.ambient.sky);
    atmo.uAmbientGround.value.set(overrides.ambientGround ?? lighting.ambient.ground);
    atmo.uAmbientIntensity.value = overrides.ambientIntensity ?? lighting.ambient.intensity;
    const cs = overrides.cloudShadow;
    atmo.uCloudShadow.value = cs?.strength ?? 0;
    atmo.uCloudShadowScale.value = cs?.scale ?? 0.02;
    atmo.uCloudShadowCoverage.value = cs?.coverage ?? 0.1;
    atmo.uCloudShadowDrift.value.set(...(cs?.drift ?? [0.6, 0.2]));
    atmo.uCloudShadowOffset.value.set(...(cs?.offset ?? [0, 0]));
  }

  useLayoutEffect(() => {
    gl.shadowMap.enabled = shadows;
    gl.shadowMap.type = THREE.PCFShadowMap;
    gl.toneMapping = THREE.NoToneMapping; // tone mapping happens in CinematicPost
  }, [gl, shadows]);

  const sunPos = useMemo(() => new THREE.Vector3(...shadowFocus).addScaledVector(sunDir, 80), [shadowFocus, sunDir]);
  const target = useMemo(() => {
    const o = new THREE.Object3D();
    o.position.set(...shadowFocus);
    return o;
  }, [shadowFocus]);

  const ctx = useMemo<CelestialCtx>(() => ({ atmo, world, lighting, overrides, time, sunDir }), [atmo, world, lighting, overrides, time, sunDir]);

  return (
    <Ctx.Provider value={ctx}>
      <primitive object={target} />
      <directionalLight
        position={sunPos}
        target={target}
        color={overrides.sunColor ?? lighting.sun.color}
        intensity={overrides.sunIntensity ?? lighting.sun.intensity}
        castShadow={shadows}
        shadow-mapSize={[shadowMapSize, shadowMapSize]}
        shadow-bias={-0.0004}
        shadow-normalBias={shadowNormalBias}
        shadow-radius={lighting.shadowSoftness}
        shadow-camera-left={-shadowExtent}
        shadow-camera-right={shadowExtent}
        shadow-camera-top={shadowExtent}
        shadow-camera-bottom={-shadowExtent}
        shadow-camera-near={1}
        shadow-camera-far={200}
      />
      <hemisphereLight
        args={[
          overrides.ambientSky ?? lighting.ambient.sky,
          overrides.ambientGround ?? lighting.ambient.ground,
          overrides.ambientIntensity ?? lighting.ambient.intensity,
        ]}
      />
      {children}
    </Ctx.Provider>
  );
};
