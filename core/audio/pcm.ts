/** Decoded audio: one Float32Array per channel, nominal range -1…1. */
export interface Pcm {
  sampleRate: number;
  channels: Float32Array[];
}

export const pcmSeconds = (pcm: Pcm): number => (pcm.channels[0]?.length ?? 0) / pcm.sampleRate;

/** Average of all channels. */
export function toMono(pcm: Pcm): Float32Array {
  const [first, ...rest] = pcm.channels;
  if (!first) return new Float32Array(0);
  if (!rest.length) return first;
  const out = Float32Array.from(first);
  for (const c of rest) for (let i = 0; i < out.length; i++) out[i]! += c[i]!;
  for (let i = 0; i < out.length; i++) out[i]! /= pcm.channels.length;
  return out;
}
