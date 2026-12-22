import React from "react";
import { SubtitleTrack } from "../../../core/typography";
import { useProjectVideo } from "../../../core/workflow";
import { useColors, useType } from "./shared";

export const Overlay: React.FC = () => {
  const { cues, safeArea, script } = useProjectVideo();
  const { foreground } = useColors();
  const { subtitle } = useType();
  return <SubtitleTrack cues={cues} preset={subtitle} safeArea={safeArea} color={foreground} keepTogether={script.keepTogether} />;
};
