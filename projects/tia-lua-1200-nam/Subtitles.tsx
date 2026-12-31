import React, { useEffect, useMemo, useState } from "react";
import { staticFile, useDelayRender } from "remotion";
import { resolvePreset, SubtitleTrack } from "../../core/typography";
import { useProjectVideo } from "../../core/workflow";
import { REALISTIC_PRESETS } from "../../styles/realistic/src/text";
import { keepTogether, subtitles } from "./timing";

export const mediaUrl = (path: string) => /^https?:\/\//.test(path) ? path : staticFile(path);

function useRecording(path?: string) {
  const [data, setData] = useState<unknown>();
  const { delayRender, continueRender, cancelRender } = useDelayRender();
  useEffect(() => {
    if (!path) return;
    const handle = delayRender("Read narration word times");
    const request = new AbortController();
    fetch(mediaUrl(path), { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`Cannot read ${path}: HTTP ${response.status}`);
        return response.json();
      })
      .then((value) => {
        setData(value);
        continueRender(handle);
      })
      .catch((error) => { if (!request.signal.aborted) cancelRender(error); });
    return () => {
      request.abort();
      continueRender(handle);
    };
  }, [path, delayRender, continueRender, cancelRender]);
  return data;
}

export const Subtitles: React.FC<{ timing?: string }> = ({ timing }) => {
  const { timeline, safeArea, project } = useProjectVideo();
  const data = useRecording(timing);
  const cues = useMemo(() => subtitles(timeline.lines, data), [timeline, data]);
  return (
    <SubtitleTrack
      cues={cues} preset={resolvePreset(REALISTIC_PRESETS.subtitle, project)}
      safeArea={safeArea} maxWidth={project.width - safeArea.left - safeArea.right - 24}
      offset={{ y: -16 }} keepTogether={keepTogether} transition={{ frames: 0 }}
      color="#fff9f0" outline={{ color: "#140e0a", width: 0.095 }}
      shadow="0 3px 10px #080505, 0 2px 4px #080505"
    />
  );
};
