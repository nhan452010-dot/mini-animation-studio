import { createContext, useContext } from "react";
import type { SafeArea } from "../../render/formats";
import type { ResolvedSelection } from "../../style-registry";
import type { Cue } from "../../typography/subtitles/types";
import type { Script, Storyboard, StoryboardScene, VideoProject } from "../schemas";
import type { ProjectTimeline, TimelineScene } from "../timeline";

export interface ProjectVideoContextValue {
  project: VideoProject;
  script: Script;
  storyboard: Storyboard;
  timeline: ProjectTimeline;
  /** Subtitles of the whole video, in video time. Draw them in the overlay. */
  cues: Cue[];
  safeArea: SafeArea;
  selection: ResolvedSelection;
}

export interface SceneContextValue {
  /** Storyboard entry: title, on-screen text, intent. */
  scene: StoryboardScene;
  timing: TimelineScene;
  /**
   * Script line with frames counted from the start of the scene, for syncing pictures to words.
   * `at("mọi màu")` is the frame in which that phrase begins, and follows the recording.
   */
  line: (id: string) => { text: string; from: number; to: number; at: (phrase: string) => number };
}

export const ProjectVideoContext = createContext<ProjectVideoContextValue | null>(null);
export const SceneContext = createContext<SceneContextValue | null>(null);

export function useProjectVideo(): ProjectVideoContextValue {
  const value = useContext(ProjectVideoContext);
  if (!value) throw new Error("useProjectVideo() must be used inside a video project (defineVideoProject).");
  return value;
}

/** Data of the current scene. useCurrentFrame() already counts from the start of the scene. */
export function useScene(): SceneContextValue {
  const value = useContext(SceneContext);
  if (!value) throw new Error("useScene() must be used inside a scene component of a video project.");
  return value;
}
