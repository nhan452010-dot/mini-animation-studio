/** Severity of a QA finding. "intentional" = matches a declared artistic decision; never fails a run. */
export type QaSeverity = "error" | "warning" | "info" | "intentional";

export type QaCheckId =
  | "format"
  | "black-frames"
  | "frozen-frames"
  | "missing-frames"
  | "flicker"
  | "discontinuity"
  | "audio-presence"
  | "audio-silence"
  | "audio-clipping"
  | "audio-stereo"
  | "audio-loudness"
  | "av-duration"
  | "camera"
  | "layout-safe-area"
  | "layout-overflow"
  | "assets"
  | "thresholds";

export interface QaIssue {
  check: QaCheckId;
  severity: QaSeverity;
  message: string;
  /** Inclusive frame range the issue covers, when it is frame-based. */
  frames?: [number, number];
  /** Time range in seconds, for audio issues. */
  seconds?: [number, number];
  /** Measured value(s) behind the finding. */
  measured?: Record<string, number | string | boolean | null>;
}

export type QaStatus = "pass" | "warn" | "fail" | "skipped";

export interface QaCheckResult {
  check: QaCheckId;
  status: QaStatus;
  summary: string;
  issues: QaIssue[];
}

/** Overall status: fail if any error, warn if any warning, else pass. Intentional/info never fail. */
export function statusOf(issues: QaIssue[]): QaStatus {
  if (issues.some((i) => i.severity === "error")) return "fail";
  if (issues.some((i) => i.severity === "warning")) return "warn";
  return "pass";
}

export function combineStatus(statuses: QaStatus[]): QaStatus {
  if (statuses.includes("fail")) return "fail";
  if (statuses.includes("warn")) return "warn";
  return "pass";
}

/** "00:00:01:15" for frame 45 at 30 fps. */
export function timecode(frame: number, fps: number): string {
  const f = Math.round(frame);
  const totalSeconds = Math.floor(f / fps);
  const ff = String(Math.round(f - totalSeconds * fps)).padStart(2, "0");
  const ss = String(totalSeconds % 60).padStart(2, "0");
  const mm = String(Math.floor(totalSeconds / 60) % 60).padStart(2, "0");
  const hh = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
  return `${hh}:${mm}:${ss}:${ff}`;
}
