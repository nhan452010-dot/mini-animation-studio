/**
 * Effects laboratory: one technique at a time in a neutral grey scene. `off` draws the same scene without
 * the technique, for comparison and for measuring what it costs. Technical previews, not artwork.
 */
import React, { useCallback, useMemo, useState } from 'react';
import { Bloom, EffectComposer, Kuwahara, N8AO, ToneMapping } from '@react-three/postprocessing';
import { ToneMappingMode } from 'postprocessing';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { type DirectionalLight, DoubleSide, MeshPhysicalMaterial, MeshStandardMaterial, PlaneGeometry } from 'three';
import { rackFocus } from '../../camera/lens';
import { dolly, orbit } from '../../camera/moves';
import { ShotCamera } from '../../camera/react/ShotCamera';
import type { CameraShot } from '../../camera/types';
import { StudioCanvas } from '../../render/components/StudioCanvas';
import type { ClothOptions } from '../cloth';
import { addNoiseSurface, addTranslucency, waterHeight, type WaterWave } from '../materials';
import { CloudLayer, FilmGrain, HeightFog, InkOutline, LensBlur, LightShafts, VolumetricLight } from '../react/post';
import { ClothMesh, DaylightSky, DriftingParticles, FallingSheet, Grass, SoftSun, WaterSurface } from '../react/scene';
import type { Triple } from '../post';
import { type TechniqueId, TECHNIQUES } from './techniques';

export const LAB_FRAMES = 90;
const BACKGROUND = '#7d8590';
const SUN: Triple = [0.55, 0.62, 0.45];
/** In front of the camera, for effects that look into the light. */
const LOW_SUN: Triple = [-0.18, 0.3, -1];

const lens = { fov: 42, near: 0.1, far: 600, aperture: 1.4, focusDistance: 9 };
const around = orbit({ durationInFrames: LAB_FRAMES, center: [0, 1.4, 0], radius: 11, azimuth: [-14, 14], elevation: 9, target: [0, 1.7, 0], lens });
const forward = dolly({ durationInFrames: LAB_FRAMES, from: [0, 2.2, 12], to: [0, 2.2, 10.5], target: [0, 2.6, 0], lens });
const upward = dolly({ durationInFrames: LAB_FRAMES, from: [0, 2.2, 12], to: [0, 2.2, 10.5], target: [0, 5.2, 0], lens: { ...lens, fov: 54 } });
const shore = dolly({ durationInFrames: LAB_FRAMES, from: [0, 2.6, 12], to: [0, 2.6, 11], target: [0, 0.6, 0], lens });

const SHOTS: Partial<Record<TechniqueId, CameraShot>> = {
  'Light-Shafts': forward,
  'Volumetric-Light': forward,
  'Daylight-Sky': upward,
  'Cloud-Layer': upward,
  Water: shore,
  Grass: shore,
};

const COLUMNS: Triple[] = [-9, -5.5, -2, 1.5].flatMap((z): Triple[] => [[-1.8, 0, z], [1.8, 0, z]]);

const Ground: React.FC = () => (
  <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
    <planeGeometry args={[200, 200]} />
    <meshStandardMaterial color="#8d939b" roughness={0.95} />
  </mesh>
);

/** Columns in a row for depth, a ball, a knot, steps and thin rods. */
const Objects: React.FC<{ centre?: boolean }> = ({ centre = true }) => (
  <>
    {COLUMNS.map((at, i) => (
      <group key={i} position={at as [number, number, number]}>
        <mesh position={[0, 2, 0]} castShadow receiveShadow>
          <cylinderGeometry args={[0.32, 0.36, 4, 32]} />
          <meshStandardMaterial color="#b6bbc2" roughness={0.7} />
        </mesh>
        <mesh position={[0, 4.15, 0]} castShadow receiveShadow>
          <boxGeometry args={[1, 0.3, 1]} />
          <meshStandardMaterial color="#a4aab2" roughness={0.8} />
        </mesh>
      </group>
    ))}
    {centre ? (
      <>
        {[0, 1, 2].map((i) => (
          <mesh key={i} position={[0, 0.12 + 0.24 * i, 0]} castShadow receiveShadow>
            <boxGeometry args={[2.2 - 0.5 * i, 0.24, 2.2 - 0.5 * i]} />
            <meshStandardMaterial color="#9aa1aa" roughness={0.85} />
          </mesh>
        ))}
        <mesh position={[0, 1.42, 0]} castShadow receiveShadow>
          <sphereGeometry args={[0.7, 64, 40]} />
          <meshStandardMaterial color="#e4e6ea" roughness={0.4} />
        </mesh>
        <mesh position={[-0.95, 0.55, 2.4]} castShadow receiveShadow>
          <torusKnotGeometry args={[0.32, 0.11, 160, 24]} />
          <meshStandardMaterial color="#70777f" roughness={0.45} />
        </mesh>
        {[0, 1, 2, 3].map((i) => (
          <mesh key={i} position={[0.75 + 0.2 * i, 0.7, 2.6 - 0.1 * i]} castShadow receiveShadow>
            <cylinderGeometry args={[0.025, 0.025, 1.4, 10]} />
            <meshStandardMaterial color="#d5d8dd" roughness={0.5} />
          </mesh>
        ))}
      </>
    ) : null}
  </>
);

const Sun: React.FC<{ direction?: Triple; intensity?: number; onLight?: (light: DirectionalLight | null) => void }> = ({ direction = SUN, intensity = 3, onLight }) => (
  <directionalLight ref={onLight} position={[direction[0] * 40, direction[1] * 40, direction[2] * 40]} intensity={intensity} castShadow shadow-mapSize={[2048, 2048]} shadow-bias={-0.0004} shadow-normalBias={0.03}>
    <orthographicCamera attach="shadow-camera" args={[-14, 14, 14, -14, 0.1, 90]} />
  </directionalLight>
);

const WAVES: WaterWave[] = [
  { direction: [0.5, 1], length: 6, height: 0.16, steepness: 0.7 },
  { direction: [-0.6, 1], length: 3.4, height: 0.08, steepness: 0.7 },
  { direction: [1, 0.4], length: 2.1, height: 0.045, steepness: 0.8 },
  { direction: [0.1, 1], length: 1.3, height: 0.025, steepness: 0.8 },
];

const Buoy: React.FC = () => {
  const frame = useCurrentFrame();
  const time = frame / useVideoConfig().fps;
  const at = (x: number, z: number) => waterHeight(WAVES, x, z, time);
  const tilt = [Math.atan2(at(0, 0.5) - at(0, -0.5), 1), 0, Math.atan2(at(-0.5, 0) - at(0.5, 0), 1)] as const;
  return (
    <group position={[0, at(0, 0), 0]} rotation={[-tilt[0], tilt[1], -tilt[2]]}>
      <mesh castShadow>
        <sphereGeometry args={[0.6, 40, 24]} />
        <meshStandardMaterial color="#e4e6ea" roughness={0.5} />
      </mesh>
      <mesh position={[0, 1, 0]} castShadow>
        <cylinderGeometry args={[0.05, 0.05, 1.4, 12]} />
        <meshStandardMaterial color="#5f666e" />
      </mesh>
    </group>
  );
};

const BANNER: ClothOptions = { width: 2.2, height: 2.6, origin: [-1.1, 3.9, 0], columns: 26, rows: 30, wind: [0.5, 0, 1.8], pinned: (c, r) => r === 0 && c % 13 === 0 };
const DRAPE: ClothOptions = { width: 1.6, height: 1.7, origin: [-0.4, 1.9, 3], columns: 22, rows: 26, wind: [0, 0, -1.2], spheres: [{ center: [0.4, 0.9, 2.65], radius: 0.45 }] };

const Leaves: React.FC<{ through: boolean }> = ({ through }) => {
  const material = useMemo(() => {
    const m = new MeshStandardMaterial({ color: '#8f969e', roughness: 0.7, side: DoubleSide });
    if (through) addTranslucency(m).setParams({ color: '#dfe3e8', strength: 0.9, power: 3, distortion: 0.3 });
    return m;
  }, [through]);
  return (
    <>
      {[0, 1, 2, 3, 4].map((i) => (
        <mesh key={i} material={material} position={[Math.sin(i * 2.4) * 0.9, 1.6 + i * 0.45, 1 + Math.cos(i * 2.4) * 0.6]} rotation={[0.3 * Math.sin(i), i * 0.5 - 1, 0.6 - 0.3 * i]} scale={[1, 0.55, 0.05]} castShadow>
          <sphereGeometry args={[0.7, 40, 24]} />
        </mesh>
      ))}
    </>
  );
};

const Clear: React.FC<{ on: boolean }> = ({ on }) => {
  const material = useMemo(() => (on ? new MeshPhysicalMaterial({ color: '#ffffff', transmission: 1, thickness: 0.8, ior: 1.4, roughness: 0.08 }) : new MeshStandardMaterial({ color: '#e4e6ea', roughness: 0.08 })), [on]);
  return (
    <mesh position={[0, 1.6, 2.2]} material={material} castShadow>
      <sphereGeometry args={[0.95, 64, 40]} />
    </mesh>
  );
};

const Rocks: React.FC<{ on: boolean }> = ({ on }) => {
  const [stone, wood] = useMemo(() => {
    const a = new MeshStandardMaterial({ color: '#a9afb7', roughness: 0.95 });
    const b = new MeshStandardMaterial({ color: '#8a9099', roughness: 0.8 });
    if (on) {
      addNoiseSurface(a).setParams({ color: '#5c636c', scale: 2.2, amount: 0.5, relief: 0.35 });
      addNoiseSurface(b).setParams({ color: '#454b53', scale: 5, amount: 0.55, relief: 0.12, stretch: [1, 0.08, 1] });
    }
    return [a, b];
  }, [on]);
  return (
    <>
      <mesh position={[-0.7, 0.9, 2]} material={stone} castShadow receiveShadow>
        <icosahedronGeometry args={[0.95, 5]} />
      </mesh>
      <mesh position={[1, 1.1, 1.8]} material={wood} castShadow receiveShadow>
        <cylinderGeometry args={[0.42, 0.5, 2.2, 48]} />
      </mesh>
    </>
  );
};

const Fall: React.FC = () => {
  const geometry = useMemo(() => {
    const g = new PlaneGeometry(1.8, 3.9, 24, 48);
    const p = g.getAttribute('position');
    for (let i = 0; i < p.count; i++) {
      const down = Math.max(0, 0.5 - p.getY(i) / 3.9);
      p.setXYZ(i, p.getX(i) * (1 + 0.15 * down), p.getY(i) + 1.95, 1.1 + 0.55 * Math.sqrt(down) + 0.12 * Math.cos(p.getX(i) * 2.2));
    }
    return g;
  }, []);
  return <FallingSheet geometry={geometry} color="#8b98a4" streakColor="#f4f7fa" />;
};

const Emitters: React.FC = () => (
  <>
    {[-1, 0, 1].map((i) => (
      <mesh key={i} position={[i * 0.75, 2.75, 1]}>
        <sphereGeometry args={[0.16, 32, 20]} />
        <meshStandardMaterial color="#000000" emissive="#ffffff" emissiveIntensity={i === 0 ? 9 : 4} />
      </mesh>
    ))}
  </>
);

const Scene: React.FC<{ technique: TechniqueId; on: boolean; onLight: (light: DirectionalLight | null) => void }> = ({ technique, on, onLight }) => {
  switch (technique) {
    case 'Light-Shafts':
    case 'Volumetric-Light':
      return (
        <>
          <hemisphereLight args={['#cfd6de', '#5b6168', 0.8]} />
          <Sun direction={LOW_SUN} intensity={3} onLight={onLight} />
          <Ground />
          <Objects />
        </>
      );
    case 'Soft-Sun':
      return (
        <>
          <hemisphereLight args={['#dfe5ec', '#5b6168', 1]} />
          {on ? <SoftSun direction={SUN} radius={2} samples={8} extent={14} mapSize={1024} /> : <Sun />}
          <Ground />
          <Objects />
        </>
      );
    case 'Daylight-Sky':
    case 'Cloud-Layer':
      return (
        <>
          <hemisphereLight args={['#cfdcec', '#5b6168', 1]} />
          <Sun direction={technique === 'Daylight-Sky' ? LOW_SUN : SUN} />
          {on && technique === 'Daylight-Sky' ? <DaylightSky sunDirection={LOW_SUN} /> : null}
          <Ground />
          <Objects />
        </>
      );
    case 'Water':
      return (
        <>
          <hemisphereLight args={['#dfe5ec', '#5b6168', 1]} />
          <Sun direction={[0.4, 0.4, -0.8]} />
          {on ? <WaterSurface size={[60, 60]} segments={[300, 300]} waves={WAVES} deepColor="#3d4852" color="#8a97a3" skyColor={BACKGROUND} foamColor="#eef1f4" /> : null}
          <Buoy />
        </>
      );
    case 'Grass':
      return (
        <>
          <hemisphereLight args={['#dfe5ec', '#5b6168', 1]} />
          <Sun direction={[0.5, 0.5, -0.6]} />
          <Ground />
          {on ? <Grass count={60000} area={[22, 26]} bladeHeight={0.75} strength={0.2} gust={0.8} gustSize={7} gustSpeed={5} direction={[1, 0.3]} /> : null}
          <Objects centre={false} />
        </>
      );
    case 'Waterfall':
      return (
        <>
          <hemisphereLight args={['#dfe5ec', '#5b6168', 1]} />
          <Sun />
          <Ground />
          <mesh position={[0, 2, 0]} castShadow receiveShadow>
            <boxGeometry args={[4, 3.95, 2.1]} />
            <meshStandardMaterial color="#6f767f" roughness={0.9} />
          </mesh>
          {on ? <Fall /> : null}
        </>
      );
    case 'Cloth':
      return (
        <>
          <hemisphereLight args={['#dfe5ec', '#5b6168', 1]} />
          <Sun />
          <Ground />
          <mesh position={[0, 3.95, 0]} castShadow>
            <boxGeometry args={[4.4, 0.08, 0.08]} />
            <meshStandardMaterial color="#5f666e" />
          </mesh>
          <mesh position={[0.4, 0.9, 2.65]} castShadow receiveShadow>
            <sphereGeometry args={[0.42, 40, 24]} />
            <meshStandardMaterial color="#e4e6ea" />
          </mesh>
          {on ? (
            <>
              <ClothMesh options={BANNER} />
              <ClothMesh options={DRAPE} />
            </>
          ) : null}
        </>
      );
    default:
      return (
        <>
          <hemisphereLight args={['#dfe5ec', '#5b6168', 1]} />
          <Sun direction={technique === 'Translucency' ? [0.25, 0.5, -0.9] : SUN} onLight={onLight} />
          <Ground />
          <Objects centre={!['Translucency', 'Transmission', 'Noise-Surface', 'Painterly'].includes(technique)} />
          {technique === 'Translucency' ? <Leaves through={on} /> : null}
          {technique === 'Transmission' ? <Clear on={on} /> : null}
          {technique === 'Noise-Surface' || technique === 'Painterly' ? <Rocks on={on || technique === 'Painterly'} /> : null}
          {technique === 'Bloom' ? <Emitters /> : null}
          {technique === 'Particles' && on ? (
            <group position={[0, 2.6, 1]}>
              <DriftingParticles count={4000} box={[9, 5.5, 9]} size={0.05} />
            </group>
          ) : null}
        </>
      );
  }
};

/** The effect of the technique, in front of tone mapping. */
const Before: React.FC<{ technique: TechniqueId; light: DirectionalLight | null }> = ({ technique, light }) => {
  const frame = useCurrentFrame();
  switch (technique) {
    case 'Height-Fog':
      return <HeightFog color="#a3acb7" sunColor="#f1f3f5" sunDirection={SUN} density={0.16} heightFalloff={0.75} start={4} />;
    case 'Lens-Blur':
      return <LensBlur focusDistance={rackFocus(frame, 15, 55, 8.2, 19)} aperture={1.4} scale={9} maxBlur={0.035} />;
    case 'Bloom':
      return <Bloom mipmapBlur intensity={0.9} luminanceThreshold={1} luminanceSmoothing={0.2} />;
    case 'Light-Shafts':
      return <LightShafts sunDirection={LOW_SUN} strength={0.5} sunSize={0.35} />;
    case 'Volumetric-Light':
      return light ? <VolumetricLight light={light} density={0.02} heightFalloff={0.12} maxDistance={40} anisotropy={0.3} steps={40} color="#8f969e" /> : <></>;
    case 'Ambient-Occlusion':
      return <N8AO aoRadius={0.8} intensity={2.5} distanceFalloff={0.6} />;
    case 'Cloud-Layer':
      return <CloudLayer bottom={26} top={48} coverage={0.62} density={0.28} scale={95} wind={[3, 1]} sunDirection={SUN} sunColor="#ffffff" shadeColor="#59616b" maxDistance={420} />;
    default:
      return <></>;
  }
};

const After: React.FC<{ technique: TechniqueId }> = ({ technique }) => {
  const { height } = useVideoConfig();
  switch (technique) {
    case 'Film-Grain':
      return <FilmGrain strength={0.16} />;
    case 'Ink-Outline':
      return <InkOutline width={0.0022} />;
    case 'Painterly':
      return <Kuwahara radius={Math.round((height * window.devicePixelRatio) / 200)} sectorCount={6} />;
    default:
      return <></>;
  }
};

export type EffectsLabProps = { technique: TechniqueId; off?: boolean; label?: boolean };

export const EffectsLab: React.FC<EffectsLabProps> = ({ technique, off = false, label = true }) => {
  const [light, setLight] = useState<DirectionalLight | null>(null);
  const onLight = useCallback((l: DirectionalLight | null) => setLight(l), []);
  const { width } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: BACKGROUND }}>
      <StudioCanvas shadows={technique === 'Variance-Shadows' && !off ? 'variance' : 'percentage'}>
        <ShotCamera shot={SHOTS[technique] ?? around} />
        <color attach="background" args={[BACKGROUND]} />
        <Scene technique={technique} on={!off} onLight={onLight} />
        <EffectComposer multisampling={4}>
          {off ? <></> : <Before technique={technique} light={light} />}
          <ToneMapping mode={ToneMappingMode.NEUTRAL} />
          {off ? <></> : <After technique={technique} />}
        </EffectComposer>
      </StudioCanvas>
      {label ? (
        <div style={{ position: 'absolute', left: width * 0.06, bottom: width * 0.08, font: `600 ${width * 0.032}px "DejaVu Sans", sans-serif`, color: '#ffffff', textShadow: '0 1px 6px rgba(0,0,0,.6)' }}>
          {TECHNIQUES.find((t) => t.id === technique)?.title}
          {off ? ' (off)' : ''}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
