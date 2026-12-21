import React, { useMemo } from "react";
import { ThreeCanvas } from "@remotion/three";
import { useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { EffectComposer, Bloom, ToneMapping } from "@react-three/postprocessing";
import { ToneMappingMode } from "postprocessing";

/**
 * Neutral, style-independent WebGL smoke test.
 * Validates: ThreeCanvas, instancing (20k instances), frame-driven animation and the postprocessing chain.
 */
export const WebGLSmokeTest: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const t = frame / fps;
  const count = 20000;
  const geo = useMemo(() => new THREE.BoxGeometry(0.06, 0.06, 0.06), []);
  const matrices = useMemo(() => {
    const out: THREE.Matrix4[] = [];
    for (let i = 0; i < count; i++) {
      const a = i * 2.399963; // golden angle
      const r = Math.sqrt(i / count) * 6;
      out.push(new THREE.Matrix4().makeTranslation(Math.cos(a) * r, Math.sin(i * 0.37) * 0.15, Math.sin(a) * r));
    }
    return out;
  }, []);
  return (
    <ThreeCanvas width={width} height={height} camera={{ position: [0, 5, 9], fov: 40 }}>
      <color attach="background" args={["#202024"]} />
      <ambientLight intensity={0.6} />
      <directionalLight position={[4, 6, 3]} intensity={2} />
      <group rotation={[0, t * 0.4, 0]}>
        <instancedMesh
          args={[geo, undefined, count]}
          ref={(m) => {
            if (!m) return;
            matrices.forEach((mm, i) => m.setMatrixAt(i, mm));
            m.instanceMatrix.needsUpdate = true;
          }}
        >
          <meshStandardMaterial color="#9a9aa0" />
        </instancedMesh>
      </group>
      <mesh position={[0, 1.2 + Math.sin(t * 2) * 0.3, 0]}>
        <sphereGeometry args={[0.6, 48, 24]} />
        <meshStandardMaterial color="#ffffff" emissive="#ffffff" emissiveIntensity={2.5} />
      </mesh>
      <EffectComposer multisampling={0}>
        <Bloom intensity={0.7} luminanceThreshold={0.85} mipmapBlur />
        <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
      </EffectComposer>
    </ThreeCanvas>
  );
};
