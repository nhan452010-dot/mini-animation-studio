/**
 * Neutral technical test scene: grey ground grid, numbered pillars, a subject on a
 * pedestal and small axis markers. Deliberately unstyled; it only exists to make
 * camera motion readable (parallax, horizon, scale references).
 */
import React, { useMemo } from 'react';
import { CanvasTexture, RepeatWrapping, SRGBColorSpace, LinearMipmapLinearFilter } from 'three';
import type { Vec3 } from '../../animation/math/vec';
import { PILLARS, REVEAL_WALL, SUBJECT } from './shots';

/** 1-unit checker with 5-unit major lines; mipmapped so it stays readable at preview resolution. */
const useGroundTexture = () =>
  useMemo(() => {
    const size = 512;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = size;
    const ctx = canvas.getContext('2d')!;
    const cell = size / 5;
    for (let y = 0; y < 5; y++) {
      for (let x = 0; x < 5; x++) {
        ctx.fillStyle = (x + y) % 2 ? '#3a3f47' : '#454b54';
        ctx.fillRect(x * cell, y * cell, cell, cell);
      }
    }
    ctx.strokeStyle = '#8a939f';
    ctx.lineWidth = 6;
    ctx.strokeRect(0, 0, size, size);
    const tex = new CanvasTexture(canvas);
    tex.wrapS = tex.wrapT = RepeatWrapping;
    tex.repeat.set(160 / 5, 160 / 5);
    tex.colorSpace = SRGBColorSpace;
    tex.minFilter = LinearMipmapLinearFilter;
    tex.anisotropy = 8;
    return tex;
  }, []);

export const NeutralScene: React.FC<{ movingSubject?: Vec3; showWall?: boolean; macroTarget?: boolean }> = ({ movingSubject, showWall, macroTarget }) => {
  const ground = useGroundTexture();
  return (
  <>
    <color attach="background" args={['#20242a']} />
    <fog attach="fog" args={['#20242a', 30, 80]} />
    <hemisphereLight args={['#d8dde6', '#3a3f47', 1.2]} />
    <directionalLight position={[8, 14, 6]} intensity={1.6} />
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
      <planeGeometry args={[160, 160]} />
      <meshStandardMaterial map={ground} roughness={1} />
    </mesh>
    {/* Axis markers at the origin: X (light), Z (dark) */}
    <mesh position={[1.5, 0.05, 0]}>
      <boxGeometry args={[3, 0.1, 0.1]} />
      <meshStandardMaterial color="#e6e6e6" />
    </mesh>
    <mesh position={[0, 0.05, 1.5]}>
      <boxGeometry args={[0.1, 0.1, 3]} />
      <meshStandardMaterial color="#6e7580" />
    </mesh>
    {PILLARS.map(([x, z, h], i) => (
      <mesh key={i} position={[x, h / 2, z]}>
        <boxGeometry args={[1, h, 1]} />
        <meshStandardMaterial color={i % 2 ? '#9aa1ab' : '#b9bec6'} roughness={0.8} />
      </mesh>
    ))}
    {/* Subject: pedestal + sphere */}
    <mesh position={[SUBJECT[0], 0.25, SUBJECT[2]]}>
      <cylinderGeometry args={[0.8, 0.9, 0.5, 32]} />
      <meshStandardMaterial color="#8a919b" />
    </mesh>
    <mesh position={SUBJECT as unknown as [number, number, number]}>
      <sphereGeometry args={[0.6, 48, 24]} />
      <meshStandardMaterial color="#f2f2f2" roughness={0.35} />
    </mesh>
    {macroTarget ? (
      // Small detail object on top of the sphere for the macro demo.
      <group position={[0, 1.85, 0]}>
        {[-0.12, 0, 0.12].map((x, i) => (
          <mesh key={i} position={[x, 0.3 + i * 0.03, 0]} rotation={[0.3 * i, 0.5 * i, 0]}>
            <boxGeometry args={[0.08, 0.08, 0.08]} />
            <meshStandardMaterial color={['#d0d4da', '#ffffff', '#9aa1ab'][i]} />
          </mesh>
        ))}
        <mesh position={[0, 0.15, 0]}>
          <cylinderGeometry args={[0.02, 0.02, 0.3, 12]} />
          <meshStandardMaterial color="#9aa1ab" />
        </mesh>
      </group>
    ) : null}
    {movingSubject ? (
      <mesh position={movingSubject as unknown as [number, number, number]}>
        <boxGeometry args={[0.8, 0.8, 0.8]} />
        <meshStandardMaterial color="#ffffff" emissive="#555555" />
      </mesh>
    ) : null}
    {showWall ? (
      <mesh position={REVEAL_WALL.center as unknown as [number, number, number]}>
        <boxGeometry args={REVEAL_WALL.size as unknown as [number, number, number]} />
        <meshStandardMaterial color="#5d636c" roughness={1} />
      </mesh>
    ) : null}
  </>
  );
};
