import { describe, expect, it } from "vitest";
import { detectClipping, detectStereo, type AudioStats } from "./audio-detectors";
import { DEFAULT_QA_THRESHOLDS as th } from "./config";

const stats = (over: Partial<AudioStats>): AudioStats => ({
  sampleRate: 48000, windowSeconds: 0.05, durationSec: 1, windows: [], clipEvents: [], peak: 0.5, rmsDb: -20, channelRmsDb: [-20, -20], monoRmsDb: -20, ...over,
});

describe("stereo checks", () => {
  it("accepts mono, identical, unrelated and silent channels", () => {
    expect(detectStereo(stats({ channelRmsDb: [-20] }), th)).toEqual([]);
    expect(detectStereo(stats({}), th)).toEqual([]);
    expect(detectStereo(stats({ monoRmsDb: -23 }), th)).toEqual([]);
    expect(detectStereo(stats({ rmsDb: -Infinity, channelRmsDb: [-Infinity, -Infinity], monoRmsDb: -Infinity }), th)).toEqual([]);
  });
  it("reports cancellation and a dead channel", () => {
    expect(detectStereo(stats({ monoRmsDb: -Infinity }), th)).toMatchObject([{ severity: "error", check: "audio-stereo" }]);
    expect(detectStereo(stats({ monoRmsDb: -28 }), th)).toMatchObject([{ severity: "warning" }]);
    expect(detectStereo(stats({ channelRmsDb: [-Infinity, -17] }), th)[0]!.message).toContain("left channel");
  });
  it("names the channel that clips", () => {
    const events = (...channels: number[]) => channels.map((channel) => ({ atSec: 0.1, samples: 5, channel }));
    expect(detectClipping(stats({ clipEvents: events(1) }), th)[0]!.message).toContain("right channel");
    expect(detectClipping(stats({ clipEvents: events(0, 1) }), th)[0]!.message).not.toContain("channel ");
  });
});
