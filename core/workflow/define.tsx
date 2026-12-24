/**
 * Runtime side of a video project: `projects/<id>/index.ts` passes its data files and scene
 * components to defineVideoProject() and gets compositions back. Wrong data stops here, with a
 * message, instead of rendering a wrong video.
 */
import React from "react";
import { Sequence } from "remotion";
import type { z } from "zod";
import { AudioMixSchema, NarrationSchema } from "../audio/schema";
import type { CompositionDef } from "../render/compositions";
import type { StyleRegistry } from "../style-registry";
import type { FontSet } from "../typography/font-loading";
import { SUBTITLE_RULES, type SubtitleRules } from "../typography/subtitles/types";
import { ProjectVideo, type ProjectVideoProps } from "./react/ProjectVideo";
import type { ProjectVideoContextValue } from "./react/context";
import { ScriptSchema, StoryboardSchema, VideoProjectSchema } from "./schemas";
import { projectSound, selectedSound } from "./sound";
import { buildTimeline, projectSafeArea, timelineCues } from "./timeline";

export interface VideoProjectDefinition {
  /** Contents of project.json, script.json and storyboard.json, as imported. */
  project: unknown;
  script: unknown;
  storyboard: unknown;
  /** Contents of narration.json. Lines that are not in it yet use an estimate from their text. */
  narration?: unknown;
  /** Contents of audio.json: music, ambience, effects and levels. */
  audio?: unknown;
  registry: StyleRegistry;
  /** One component per storyboard scene id. */
  scenes: Readonly<Record<string, React.ComponentType>>;
  overlay?: React.ComponentType;
  fonts?: FontSet[];
  /** Default: the studio rules for the orientation of the canvas. */
  subtitleRules?: SubtitleRules;
}

export interface InstalledVideoProject {
  id: string;
  compositions: CompositionDef[];
}

export const mainCompositionId = (projectId: string) => `Project-${projectId}-Main`;
export const sceneCompositionId = (projectId: string, sceneId: string) => `Project-${projectId}-Scene-${sceneId}`;

function parse<S extends z.ZodType>(schema: S, data: unknown, file: string): z.output<S> {
  const result = schema.safeParse(data);
  if (!result.success) throw new Error(`${file} is invalid:\n${result.error.issues.map((i) => `  ${i.path.join(".") || "(root)"}: ${i.message}`).join("\n")}`);
  return result.data;
}

export function defineVideoProject(d: VideoProjectDefinition): InstalledVideoProject {
  const project = parse(VideoProjectSchema, d.project, "project.json");
  const where = `projects/${project.projectId}`;
  const script = parse(ScriptSchema, d.script, `${where}/script.json`);
  const storyboard = parse(StoryboardSchema, d.storyboard, `${where}/storyboard.json`);
  const narration = d.narration === undefined ? undefined : parse(NarrationSchema, d.narration, `${where}/narration.json`);
  const audio = d.audio === undefined ? undefined : parse(AudioMixSchema, d.audio, `${where}/audio.json`);
  const timeline = buildTimeline({ project, script, storyboard, narration: narration?.lines });
  const selection = d.registry.resolveSelection(project);
  const problems = [...timeline.issues.filter((i) => i.level === "error"), ...selection.issues.filter((i) => i.level === "error")].map((i) => i.message);
  const ids = storyboard.scenes.map((s) => s.id);
  const missing = ids.filter((id) => !d.scenes[id]);
  const extra = Object.keys(d.scenes).filter((id) => !ids.includes(id));
  if (missing.length) problems.push(`No component for scene(s) ${missing.join(", ")}.`);
  if (extra.length) problems.push(`Component(s) for scenes that are not in the storyboard: ${extra.join(", ")}.`);
  if (problems.length) throw new Error(`${where} cannot be built:\n${problems.map((p) => `  ${p}`).join("\n")}`);

  const { width, height, fps } = project;
  const sound = projectSound(timeline, narration, audio, selectedSound(d.registry, selection));
  if (sound.problems.length) throw new Error(`${where}/audio.json: ${sound.problems.join(" ")}`);
  const rules = d.subtitleRules ?? (width > height ? SUBTITLE_RULES.horizontal : SUBTITLE_RULES.vertical);
  const value: ProjectVideoContextValue = {
    project, script, storyboard, timeline, selection,
    cues: timelineCues(timeline, rules, script.keepTogether),
    safeArea: projectSafeArea(project),
  };
  const props: ProjectVideoProps = { value, registry: d.registry, scenes: d.scenes, overlay: d.overlay, sound, fonts: d.fonts ?? [] };
  const Main: React.FC = () => <ProjectVideo {...props} />;
  const canvas = { fps, width, height };
  return {
    id: project.projectId,
    compositions: [
      { id: mainCompositionId(project.projectId), component: Main, durationInFrames: timeline.durationInFrames, ...canvas },
      // The same video, cut to one scene: quick to preview, with its transition and subtitles in place.
      ...timeline.scenes.map((s): CompositionDef => ({
        id: sceneCompositionId(project.projectId, s.id),
        component: () => (
          <Sequence from={-s.from} layout="none">
            <Main />
          </Sequence>
        ),
        durationInFrames: s.durationInFrames,
        ...canvas,
      })),
    ],
  };
}
