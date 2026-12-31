import React from "react";
import { Html5Audio, staticFile } from "remotion";
import { dbToGain, duckAmount, type Span } from "../../core/audio/gain";
import film from "../../blender/tia-lua-1200-nam/film.json";

// Preview balance for film-length stems. Final loudness and limiting belong to the sound kit.
const levels = { voice: 1, hits: 0.95, texture: 0.8, beat: 0.9, music: 0.62 };
export type Tracks = Partial<Record<keyof typeof levels, string>>;
export const mediaUrl = (path: string) => /^https?:\/\//.test(path) ? path : staticFile(path);

export const Sound: React.FC<{ tracks: Tracks; speech: Span[] }> = ({ tracks, speech }) => {
  return (Object.keys(levels) as (keyof Tracks)[]).map((name) => {
    const file = tracks[name];
    if (!file) return null;
    const level = levels[name];
    const duck = tracks.voice && (name === "music" || name === "texture");
    const volume = (frame: number) => {
      const depth = duckAmount(frame / film.fps, speech, { attack: 0.12, hold: 0.15, release: 0.32 });
      return level * dbToGain(-10 * depth);
    };
    return <Html5Audio key={name} name={name} src={mediaUrl(file)} volume={duck ? volume : level} />;
  });
};
