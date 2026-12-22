/** Pure audio detectors operating on windowed statistics (core/qa/node/analyze-audio.ts). */
import type { QaContext, QaThresholds } from "./config";
import type { QaIssue } from "./types";

export interface AudioWindow {
  /** RMS of the window in dBFS, power averaged over the channels (−Infinity for digital silence). */
  rmsDb: number;
  /** Peak magnitude 0-1+ in any channel (decoded float audio can exceed 1). */
  peak: number;
}

export interface AudioStats {
  sampleRate: number;
  windowSeconds: number;
  durationSec: number;
  windows: AudioWindow[];
  /** Clipping events in time order: channel, start time and length (samples) of each run of clipped samples. */
  clipEvents: { atSec: number; samples: number; channel: number }[];
  peak: number;
  /** Power averaged over the channels. */
  rmsDb: number;
  /** RMS of each channel. */
  channelRmsDb: number[];
  /** RMS of the average of all channels: what a phone with one speaker plays. */
  monoRmsDb: number;
  /** EBU R128 measurement, when FFmpeg's ebur128 filter is available. */
  loudness?: { integratedLufs: number; truePeakDb: number; lra: number } | null;
}

export const toDb = (x: number) => (x > 0 ? 20 * Math.log10(x) : -Infinity);
const r = (n: number, d = 2) => (Number.isFinite(n) ? Math.round(n * 10 ** d) / 10 ** d : n);

export function detectSilence(stats: AudioStats, th: QaThresholds, ctx: QaContext): QaIssue[] {
  const w = stats.windowSeconds;
  const runs: [number, number][] = [];
  stats.windows.forEach((win, i) => {
    if (win.rmsDb >= th.audio.silenceDb) return;
    const last = runs[runs.length - 1];
    if (last && last[1] === i - 1) last[1] = i;
    else runs.push([i, i]);
  });
  const total = stats.windows.length;
  return runs
    .map(([a, b]) => [a * w, Math.min(stats.durationSec, (b + 1) * w)] as [number, number])
    .filter(([s, e]) => e - s >= th.audio.minSilenceSeconds)
    .map(([s, e]) => {
      const whole = e - s >= stats.durationSec - w * 2 && total > 0;
      const intentional = ctx.intentional.silence.some(([x, y]) => s >= x - w && e <= y + w);
      return {
        check: "audio-silence" as const,
        severity: intentional ? ("intentional" as const) : whole ? ("error" as const) : ("warning" as const),
        seconds: [r(s), r(e)] as [number, number],
        message: whole
          ? "The audio track is silent for its whole duration."
          : `Silence for ${r(e - s)} s (below ${th.audio.silenceDb} dBFS)${intentional ? " (declared intentional)" : ""}.`,
        measured: { seconds: r(e - s) },
      };
    });
}

const channelName = (index: number, count: number) => (count === 2 ? ["the left channel", "the right channel"][index]! : `channel ${index + 1}`);

/** Stereo defects that are easy to miss on headphones: a dead channel, and sound that cancels out in mono. */
export function detectStereo(stats: AudioStats, th: QaThresholds): QaIssue[] {
  const levels = stats.channelRmsDb;
  if (levels.length !== 2 || stats.rmsDb < th.audio.silenceDb) return [];
  const dead = levels.findIndex((db) => db < th.audio.silenceDb);
  if (dead >= 0)
    return [{ check: "audio-stereo", severity: "warning", message: `There is no sound in ${channelName(dead, 2)}.`, measured: { leftDb: r(levels[0]!), rightDb: r(levels[1]!) } }];
  const loss = stats.rmsDb - stats.monoRmsDb;
  if (loss <= th.audio.maxMonoLossDb) return [];
  return [{
    check: "audio-stereo",
    severity: loss > 2 * th.audio.maxMonoLossDb ? "error" : "warning",
    message: `The channels cancel each other: on one speaker (most phones) the sound is ${Number.isFinite(loss) ? `${r(loss, 1)} dB quieter` : "silent"}.`,
    measured: { monoLossDb: Number.isFinite(loss) ? r(loss) : 999 },
  }];
}

export function detectClipping(stats: AudioStats, th: QaThresholds): QaIssue[] {
  const issues: QaIssue[] = [];
  if (stats.clipEvents.length > th.audio.maxClipEvents) {
    const first = stats.clipEvents[0]!;
    const last = stats.clipEvents[stats.clipEvents.length - 1]!;
    const channels = [...new Set(stats.clipEvents.map((e) => e.channel))];
    const where = channels.length < stats.channelRmsDb.length ? ` in ${channels.map((c) => channelName(c, stats.channelRmsDb.length)).join(", ")}` : "";
    issues.push({
      check: "audio-clipping",
      severity: "error",
      seconds: [r(first.atSec), r(last.atSec)],
      message: `${stats.clipEvents.length} clipping event(s)${where} (≥ ${th.audio.minClipRunSamples} consecutive samples at ≥ ${th.audio.clipLevel} full scale), first at ${r(first.atSec)} s.`,
      measured: { events: stats.clipEvents.length, peak: r(stats.peak, 4) },
    });
  }
  if (stats.loudness && stats.loudness.truePeakDb > th.audio.maxTruePeakDb) {
    issues.push({
      check: "audio-clipping",
      severity: "warning",
      message: `True peak ${r(stats.loudness.truePeakDb, 1)} dBTP exceeds ${th.audio.maxTruePeakDb} dBTP (risk of clipping after encoding).`,
      measured: { truePeakDb: r(stats.loudness.truePeakDb, 1) },
    });
  }
  return issues;
}
