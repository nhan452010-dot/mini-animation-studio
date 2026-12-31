import React, { useEffect, useMemo, useState } from "react";
import { useDelayRender } from "remotion";
import { resolvePreset, SubtitleTrack } from "../../core/typography";
import film from "../../blender/tia-lua-1200-nam/film.json";
import { useProjectVideo } from "../../core/workflow";
import { REALISTIC_PRESETS } from "../../styles/realistic/src/text";
import { keepTogether, subtitles } from "./timing";
import { mediaUrl, Sound, type Tracks } from "./Sound";

// Keep the S07 line between the two fountains. Only break the complete cue,
// so a recording that already splits it keeps its own pages.
const throneLine = film.lines.find(({ id }) => id === "L06")!.text;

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

export const Subtitles: React.FC<{ timing?: string; audio?: Tracks }> = ({ timing, audio }) => {
  const { timeline, safeArea, project } = useProjectVideo();
  const data = useRecording(timing);
  const cues = useMemo(() => subtitles(timeline.lines, data).map((cue) =>
    cue.text === throneLine ? { ...cue, text: cue.text.replace("… ", "…\n") } : cue
  ), [timeline, data]);
  return (
    <>
      {audio && <Sound tracks={audio} speech={cues} />}
      <SubtitleTrack
        cues={cues} preset={resolvePreset({ ...REALISTIC_PRESETS.subtitle, size: 0.044 }, project)}
        safeArea={{ ...safeArea, bottom: project.height * 0.06 }}
        keepTogether={keepTogether} transition={{ frames: 0 }}
        color="#fff9f0" outline={{ color: "#140e0a", width: 0.044 }}
        shadow="0 3px 12px #080505, 0 2px 5px #080505"
      />
    </>
  );
};
