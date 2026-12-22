import React from "react";
import { AbsoluteFill } from "remotion";
import { useScene } from "../../../core/workflow";

/** useCurrentFrame() starts at 0 with the scene; useScene().line("line-1") gives the frames of a spoken line. */
export const Opening: React.FC = () => {
  const { scene } = useScene();
  return <AbsoluteFill data-scene={scene.id} />;
};
