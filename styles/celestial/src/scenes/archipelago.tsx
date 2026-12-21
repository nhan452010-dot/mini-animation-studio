import React, { useMemo } from "react";
import { VolumetricClouds } from "../env/VolumetricClouds";
import { CloudField, scatterClusters } from "../env/Clouds";
import { FloatingIsland, makeIslandShape } from "../env/FloatingIsland";
import { ForestTrees, TreeSpec } from "../env/Trees";
import { MistPuffs, Waterfall } from "../env/Waterfall";
import { mulberry32 } from "../lib/rng";

/**
 * Shared "Sky Archipelago" set used by the Floating Islands (SF03) and Celestial Waterfall (SF06) hero
 * frames: a cloud sea (raymarched slab + near lobe clusters), one hero island with a grove and a waterfall
 * that pours off its lip into the clouds, and satellite islands at staggered heights and depths so a tall
 * 9:16 frame reads in vertical layers (high island → hero island → cloud sea).
 */
export const SEA_TOP = 118;
export const SEA_BOTTOM = 40;

export type IslandDef = { position: [number, number, number]; radius: number; depth: number; seed: number; rotation: number; trees?: number; grass?: number };

export const HERO_ISLAND: IslandDef = { position: [0, 190, -260], radius: 40, depth: 62, seed: 5, rotation: 0.7, trees: 9, grass: 60000 };

export const ARCHIPELAGO: IslandDef[] = [
  HERO_ISLAND,
  { position: [92, 262, -430], radius: 22, depth: 34, seed: 9, rotation: 2.4, trees: 4 },
  { position: [170, 214, -720], radius: 62, depth: 80, seed: 17, rotation: 0.2, trees: 0 },
  { position: [58, 168, -150], radius: 8, depth: 12, seed: 23, rotation: 1.3 },
  { position: [-72, 178, -205], radius: 12, depth: 18, seed: 29, rotation: 0.9, trees: 1 },
  { position: [-270, 236, -930], radius: 46, depth: 60, seed: 31, rotation: 1.7 },
  { position: [120, 300, -560], radius: 14, depth: 22, seed: 37, rotation: 2.9 },
];

/** Lip point on the hero island in direction `theta` (radians, xz-plane), used to seat the waterfall. */
export const heroLip = (theta: number): [number, number, number] => {
  const isl = HERO_ISLAND;
  const shape = makeIslandShape({ position: isl.position, radius: isl.radius, topHeight: isl.radius * 0.12, seed: isl.seed, rotation: isl.rotation });
  const R = shape.outline(theta) * 0.985;
  const x = isl.position[0] + Math.cos(theta) * R;
  const z = isl.position[2] + Math.sin(theta) * R;
  return [x, shape.topY(x, z) - 0.6, z];
};

export const WATERFALL_THETA = 2.0; // faces -x / +z: the sunlit side toward the default camera

export type ArchipelagoSceneProps = {
  quality?: "preview" | "final";
  waterfall?: boolean;
  /** Extra near-camera lobe clusters (x, z centre, radius) for foreground depth. */
  nearClouds?: { center: [number, number]; radius: number; count: number; seed: number; size?: [number, number] }[];
  cloudCoverage?: number;
};

export const ArchipelagoScene: React.FC<ArchipelagoSceneProps> = ({ quality = "final", waterfall = true, nearClouds = [], cloudCoverage = 0.5 }) => {
  const preview = quality === "preview";

  const trees = useMemo(() => {
    const out: TreeSpec[] = [];
    ARCHIPELAGO.forEach((isl, ii) => {
      if (!isl.trees) return;
      const shape = makeIslandShape({ position: isl.position, radius: isl.radius, topHeight: isl.radius * 0.12, seed: isl.seed, rotation: isl.rotation });
      const rnd = mulberry32(isl.seed * 101 + ii);
      let tries = 0;
      while (out.filter((t) => t.seed! >= ii * 100 && t.seed! < ii * 100 + 100).length < isl.trees && tries < 200) {
        tries++;
        const a = rnd() * Math.PI * 2;
        const r = Math.sqrt(rnd()) * isl.radius * 0.7;
        const x = isl.position[0] + Math.cos(a) * r;
        const z = isl.position[2] + Math.sin(a) * r;
        if (!shape.inside(x, z, 0.72)) continue;
        // keep the waterfall's source clear on the hero island
        if (ii === 0 && Math.abs(Math.atan2(Math.sin(a - WATERFALL_THETA), Math.cos(a - WATERFALL_THETA))) < 0.55 && r > isl.radius * 0.3) continue;
        const h = isl.radius * (0.2 + rnd() * 0.22);
        out.push({ position: [x, shape.topY(x, z) - 0.2, z], height: h, trunkRadius: h * 0.042, canopyRadius: h * 0.46, seed: ii * 100 + out.length, lean: (rnd() - 0.5) * 0.1 });
      }
    });
    return out;
  }, []);

  const near = useMemo(
    () =>
      nearClouds.flatMap((n) =>
        scatterClusters({ seed: n.seed, count: n.count, area: [n.center[0] - n.radius, n.center[1] - n.radius, n.center[0] + n.radius, n.center[1] + n.radius], y: [SEA_TOP - 26, SEA_TOP - 8], size: n.size ?? [14, 34], flatten: 0.5, lobes: [10, 16] }),
      ),
    [nearClouds],
  );

  const fallTop = useMemo(() => heroLip(WATERFALL_THETA), []);
  const fallDir: [number, number] = [Math.cos(WATERFALL_THETA), Math.sin(WATERFALL_THETA)];
  const drop = fallTop[1] - (SEA_TOP - 4);

  return (
    <group>
      <VolumetricClouds
        bottom={SEA_BOTTOM}
        top={SEA_TOP}
        center={[0, -800]}
        extent={5200}
        coverage={cloudCoverage}
        density={0.14}
        shapeScale={300}
        shapeScaleY={160}
        detailScale={95}
        detailStrength={0.32}
        wind={[3.5, 1.2]}
        steps={preview ? 64 : 110}
        lightSteps={preview ? 4 : 5}
        lightStep={6}
        minStep={2.5}
        stepGrowth={preview ? 0.035 : 0.022}
        shadowColor="#6f76aa"
        ambientTop="#e4ecf8"
        ambient={0.8}
        brightness={0.85}
        silver={0.85}
        powder={0.55}
        edgeFade={1500}
      />
      {near.length > 0 && <CloudField clusters={near} drift={[3.5, 0, 1.2]} />}
      {ARCHIPELAGO.map((isl, i) => (
        <FloatingIsland
          key={i}
          position={isl.position}
          radius={isl.radius}
          depth={isl.depth}
          seed={isl.seed}
          rotation={isl.rotation}
          grassCount={!preview && isl.grass ? isl.grass : 0}
          spires={isl.radius > 10 ? 5 : 2}
          satellites={isl.radius > 30 ? 6 : isl.radius > 12 ? 3 : 0}
        />
      ))}
      <ForestTrees
        trees={trees}
        cardsPerClump={preview ? 160 : 300}
        cardSize={[0.9, 1.6]}
        leafColors={["#2A5A48", "#5F9A58", "#CFE08A"]}
        barkColors={["#3E3340", "#7A6660", "#6E8A50"]}
        translucencyColor="#E6F59A"
        rim={0.7}
      />
      {waterfall && (
        <>
          <Waterfall origin={fallTop} direction={fallDir} width={7} drop={drop} throwSpeed={3.6} spread={1.1} flow={0.5} streaks={7} breakup={0.55} />
          <MistPuffs
            center={[fallTop[0] + fallDir[0] * 14, SEA_TOP + 2, fallTop[2] + fallDir[1] * 14]}
            radius={18}
            count={preview ? 24 : 44}
            size={[12, 26]}
            rise={12}
            opacity={0.42}
            period={8}
          />
        </>
      )}
    </group>
  );
};
