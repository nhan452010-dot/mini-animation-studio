import { useLoader } from "@react-three/fiber";
import { useMemo } from "react";
import { staticFile } from "remotion";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { clone } from "three/addons/utils/SkeletonUtils.js";
import { assetId } from "./metadata";

export const assetUrl = (id: string) => staticFile(`assets/shared/${assetId.parse(id)}/model.glb`);

export function SharedModel({ id }: { id: string }) {
  const { scene } = useLoader(GLTFLoader, assetUrl(id), loader => loader.setMeshoptDecoder(MeshoptDecoder));
  const instance = useMemo(() => clone(scene), [scene]);
  return <primitive object={instance} dispose={null} />;
}
