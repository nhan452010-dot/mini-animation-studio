import { useCurrentFrame, useVideoConfig } from "remotion";

/** Deterministic scene time in seconds, derived only from the Remotion frame. */
export const useSceneTime = (offsetSeconds = 0) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return frame / fps + offsetSeconds;
};
