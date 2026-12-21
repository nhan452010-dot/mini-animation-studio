import { useCurrentFrame } from "remotion";
import { StudioCanvas } from "../render/components/StudioCanvas";
import { SharedModel } from "./SharedModel";

export function AssetDemo() {
  const frame = useCurrentFrame();
  return (
    <StudioCanvas camera={{ position: [0, 0, 6], fov: 36 }}>
      <color attach="background" args={["#111b32"]} />
      <ambientLight intensity={0.65} />
      <directionalLight position={[4, 5, 3]} intensity={3} />
      <directionalLight position={[-4, -2, 1]} intensity={1.5} color="#a2ddff" />
      <group rotation={[0.2, frame * Math.PI / 60, -0.3]}>
        <SharedModel id="orbit-study" />
      </group>
    </StudioCanvas>
  );
}
