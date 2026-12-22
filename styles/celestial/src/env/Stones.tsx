import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { mergeGeometries, mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { useStable } from "../lib/useStable";

export type StoneSpec = {
  position: [number, number, number];
  scale: [number, number, number];
  rotation?: number;
  seed?: number;
};

/** Builds a soft, eroded stone: noise-displaced sphere, flattened base, smooth normals. */
export const makeStoneGeometry = (seed: number, detail = 5, roughness = 0.22, settle = true) => {
  // Icosahedron geometry is non-indexed: weld it first so displaced stones get smooth (not faceted) normals.
  let g: THREE.BufferGeometry = new THREE.IcosahedronGeometry(1, detail);
  g.deleteAttribute("normal");
  g.deleteAttribute("uv");
  g = mergeVertices(g);
  const n = createNoise(seed);
  const pos = g.attributes.position as THREE.BufferAttribute;
  const v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    const d = n.fbm3(v.x * 1.3, v.y * 1.3, v.z * 1.3, 4) * roughness + n.fbm3(v.x * 4, v.y * 4, v.z * 4, 2) * roughness * 0.25;
    v.multiplyScalar(1 + d);
    if (settle && v.y < -0.35) v.y = -0.35 + (v.y + 0.35) * 0.25; // settle into ground
    pos.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  return g;
};

export const Stones: React.FC<{ stones: StoneSpec[]; color?: string; rim?: number; castShadow?: boolean }> = ({
  stones: stonesProp,
  color = "#b9ad97",
  rim = 0.6,
  castShadow = true,
}) => {
  const stones = useStable(stonesProp);
  const { atmo } = useCelestial();
  const geometry = useMemo(() => {
    const parts = stones.map((s, i) => {
      const g = makeStoneGeometry(s.seed ?? 100 + i, 4);
      g.scale(...s.scale);
      g.rotateY(s.rotation ?? 0);
      g.translate(...s.position);
      return g;
    });
    return mergeGeometries(parts);
  }, [stones]);
  const material = useMemo(
    () => patchCelestialMaterial(new THREE.MeshLambertMaterial({ color }), atmo, { rim, key: "stone" }),
    [atmo, color, rim],
  );
  return <mesh geometry={geometry} material={material} castShadow={castShadow} receiveShadow />;
};
