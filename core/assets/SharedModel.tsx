import { useLoader } from "@react-three/fiber";
import { useMemo } from "react";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { clone } from "three/addons/utils/SkeletonUtils.js";
import { assetUrl } from "./urls";

export { assetUrl };

export function SharedModel({ id }: { id: string }) {
  const { scene } = useLoader(GLTFLoader, assetUrl(id), loader => loader.setMeshoptDecoder(MeshoptDecoder));
  const instance = useMemo(() => clone(scene), [scene]);
  return <primitive object={instance} dispose={null} />;
}
