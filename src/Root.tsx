import React from "react";
import { Composition } from "remotion";
import { WebGLSmokeTest } from "./diagnostics/WebGLSmokeTest";
import { compositions as celestialCompositions } from "../styles/celestial/compositions";

/**
 * Studio root. Style Packs register their compositions here
 * (each pack exports a `compositions` array).
 */
export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="WebGLSmokeTest" component={WebGLSmokeTest} durationInFrames={60} fps={30} width={720} height={1280} />
    {celestialCompositions.map((c) => (
      <Composition key={c.id} id={c.id} component={c.component} durationInFrames={c.durationInFrames} fps={c.fps} width={c.width} height={c.height} defaultProps={c.defaultProps ?? {}} />
    ))}
  </>
);
