import React, { useMemo } from "react";
import * as THREE from "three";
import { useCelestial } from "../world";
import { patchCelestialMaterial } from "../lib/atmosphere";
import { createNoise } from "../lib/noise";
import { useStable } from "../lib/useStable";

export type HeightFn = (x: number, z: number) => number;

export type TerrainProps = {
  height: HeightFn;
  size?: [number, number];
  center?: [number, number];
  segments?: [number, number];
  /** Ground colour palette: [shadowed/dry, base, lush/lit]. */
  colors?: [string, string, string];
  seed?: number;
  roughness?: number;
  receiveShadow?: boolean;
  rim?: number;
  /** Receive drifting cloud shadows (strength set by CelestialWorld overrides.cloudShadow). */
  cloudShadow?: boolean;
};

/** Organic heightfield ground with low-frequency colour variation (matte, Lambert). */
export const Terrain: React.FC<TerrainProps> = ({
  height,
  size: sizeProp = [400, 400],
  center: centerProp = [0, -120],
  segments: segmentsProp = [320, 320],
  colors: colorsProp = ["#4f6431", "#7d8f45", "#b7b65e"],
  seed = 7,
  receiveShadow = true,
  rim = 0.25,
  cloudShadow = true,
}) => {
  const size = useStable(sizeProp);
  const center = useStable(centerProp);
  const segments = useStable(segmentsProp);
  const colors = useStable(colorsProp);
  const { atmo } = useCelestial();
  const geometry = useMemo(() => {
    const g = new THREE.PlaneGeometry(size[0], size[1], segments[0], segments[1]);
    g.rotateX(-Math.PI / 2);
    g.translate(center[0], 0, center[1]);
    const pos = g.attributes.position as THREE.BufferAttribute;
    const col = new Float32Array(pos.count * 3);
    const n = createNoise(seed);
    const c0 = new THREE.Color(colors[0]);
    const c1 = new THREE.Color(colors[1]);
    const c2 = new THREE.Color(colors[2]);
    const tmp = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const z = pos.getZ(i);
      const y = height(x, z);
      pos.setY(i, y);
      const p = n.fbm2(x * 0.035, z * 0.035, 4) * 0.5 + 0.5;
      const q = n.fbm2(x * 0.006 + 40, z * 0.006, 3) * 0.5 + 0.5;
      tmp.copy(c0).lerp(c1, THREE.MathUtils.smoothstep(p, 0.15, 0.6)).lerp(c2, THREE.MathUtils.smoothstep(q * 0.7 + p * 0.3, 0.55, 0.85));
      col[i * 3] = tmp.r;
      col[i * 3 + 1] = tmp.g;
      col[i * 3 + 2] = tmp.b;
    }
    g.setAttribute("color", new THREE.BufferAttribute(col, 3));
    g.computeVertexNormals();
    return g;
  }, [height, size, center, segments, colors, seed]);
  const material = useMemo(
    () => patchCelestialMaterial(new THREE.MeshLambertMaterial({ vertexColors: true }), atmo, { rim, key: "terrain", cloudShadow }),
    [atmo, rim, cloudShadow],
  );
  return <mesh geometry={geometry} material={material} receiveShadow={receiveShadow} />;
};
