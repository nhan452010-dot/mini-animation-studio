import React from "react";
import { Html5Audio, staticFile } from "remotion";

// Preview balance for film-length stems. Final loudness and limiting belong to the sound kit.
const levels = { hits: 0.95, texture: 0.8, beat: 0.9, music: 0.8 };
export type Tracks = Partial<Record<keyof typeof levels, string>>;
const mediaUrl = (path: string) => /^https?:\/\//.test(path) ? path : staticFile(path);

export const Sound: React.FC<{ tracks: Tracks }> = ({ tracks }) =>
  (Object.keys(levels) as (keyof Tracks)[]).map((name) => {
    const file = tracks[name];
    return file ? <Html5Audio key={name} name={name} src={mediaUrl(file)} volume={levels[name]} /> : null;
  });
