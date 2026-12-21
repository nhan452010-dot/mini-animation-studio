import React from "react";
import { Composition } from "remotion";
import { WebGLSmokeTest } from "./diagnostics/WebGLSmokeTest";

/**
 * Studio root. Style Packs register their compositions here
 * (e.g. styles/<style-id>/compositions exports a <XxxCompositions /> fragment).
 */
export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="WebGLSmokeTest" component={WebGLSmokeTest} durationInFrames={60} fps={30} width={720} height={1280} />
  </>
);
