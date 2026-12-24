import React, { useMemo } from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { projectAssetUrl, sharedAssetUrl, stylePackAssetUrl } from "../../assets/urls";
import { AudioMix } from "../../audio/components/AudioMix";
import { QaLayoutProbe } from "../../qa/components/QaLayoutProbe";
import { StyleProvider, StyleScope, type StyleRegistry } from "../../style-registry";
import { FontGate, type FontSet } from "../../typography/font-loading";
import type { StoryboardScene } from "../schemas";
import { soundFile, type ProjectSound } from "../sound";
import { phraseStart, type TimelineScene } from "../timeline";
import { ProjectVideoContext, SceneContext, type ProjectVideoContextValue } from "./context";

export interface ProjectVideoProps {
  value: ProjectVideoContextValue;
  registry: StyleRegistry;
  scenes: Readonly<Record<string, React.ComponentType>>;
  /** Drawn over every scene in video time: subtitles, a watermark. */
  overlay?: React.ComponentType;
  /** Played in the Studio. A project render uses the mastered mix of the same files instead. */
  sound: ProjectSound;
  fonts: FontSet[];
}

const soundUrl = (projectId: string, file: string): string => {
  const { scope, owner, path } = soundFile(file);
  return scope === "project" ? projectAssetUrl(projectId, path) : scope === "shared" ? sharedAssetUrl(path) : stylePackAssetUrl(owner!, path);
};

const Dissolve: React.FC<{ frames: number; children: React.ReactNode }> = ({ frames, children }) => {
  // The first shared frame is already one step in and the first frame after the overlap is opaque.
  const opacity = Math.min(1, (useCurrentFrame() + 1) / (frames + 1));
  return <AbsoluteFill style={{ opacity }}>{children}</AbsoluteFill>;
};

const Scene: React.FC<{ scene: StoryboardScene; timing: TimelineScene; fps: number; text: ReadonlyMap<string, string>; children: React.ReactNode }> = ({ scene, timing, fps, text, children }) => {
  const value = useMemo(
    () => ({
      scene,
      timing,
      line: (id: string) => {
        const l = timing.lines.find((x) => x.id === id);
        if (!l) throw new Error(`Scene "${scene.id}" has no line "${id}" (it has: ${timing.lines.map((x) => x.id).join(", ") || "none"}).`);
        const frame = (seconds: number) => Math.round(seconds * fps) - timing.from;
        return { text: text.get(id) ?? "", from: frame(l.start), to: frame(l.end), at: (phrase: string) => frame(phraseStart(l, phrase)) };
      },
    }),
    [scene, timing, fps, text],
  );
  const { type } = scene.transition;
  return (
    <SceneContext.Provider value={value}>
      {type === "dissolve" && timing.transitionFrames > 0 ? <Dissolve frames={timing.transitionFrames}>{children}</Dissolve> : <AbsoluteFill>{children}</AbsoluteFill>}
    </SceneContext.Provider>
  );
};

/** The whole video: every storyboard scene at its place on the timeline, in its style, plus the overlay. */
export const ProjectVideo: React.FC<ProjectVideoProps> = ({ value, registry, scenes, overlay: Overlay, sound, fonts }) => {
  const { selection, storyboard, timeline, script } = value;
  const { projectId } = value.project;
  const text = useMemo(() => new Map(script.lines.map((l) => [l.id, l.text])), [script]);
  return (
    <AbsoluteFill>
      <FontGate fonts={fonts}>
        <ProjectVideoContext.Provider value={value}>
          <StyleProvider registry={registry} pack={selection.primary} selection={selection}>
            {timeline.scenes.map((timing, i) => {
              const scene = storyboard.scenes[i]!;
              const Component = scenes[scene.id]!;
              return (
                <Sequence key={scene.id} name={scene.title} from={timing.from} durationInFrames={timing.durationInFrames} layout="none">
                  <StyleScope styleId={scene.style}>
                    <Scene scene={scene} timing={timing} fps={timeline.fps} text={text}>
                      <Component />
                    </Scene>
                  </StyleScope>
                </Sequence>
              );
            })}
            {Overlay ? <Overlay /> : null}
          </StyleProvider>
        </ProjectVideoContext.Provider>
        {sound.audible ? <AudioMix mix={sound.mix} narration={sound.narration} identity={sound.identity} durationInFrames={timeline.durationInFrames} resolveUrl={(file) => soundUrl(projectId, file)} /> : null}
        <QaLayoutProbe />
      </FontGate>
    </AbsoluteFill>
  );
};
