/** Markdown and HTML renderings of a QA report. */
import { timecode, type QaIssue, type QaStatus } from "../types";
import type { QaReport } from "./run-qa";

const LABEL: Record<QaStatus, string> = { pass: "PASS", warn: "WARN", fail: "FAIL", skipped: "SKIPPED" };

const where = (i: QaIssue, fps: number) =>
  i.frames
    ? i.frames[0] === i.frames[1]
      ? `f${i.frames[0]} (${timecode(i.frames[0], fps)})`
      : `f${i.frames[0]}–${i.frames[1]} (${timecode(i.frames[0], fps)}–${timecode(i.frames[1], fps)})`
    : i.seconds
      ? `${i.seconds[0]}–${i.seconds[1]} s`
      : "—";

const nonDefault = (r: QaReport) => Object.entries(r.thresholdSources).map(([k, src]) => `${k} (${src})`);

export function renderReportMarkdown(r: QaReport): string {
  const v = r.probe.video;
  const lines = [
    `# Technical QA report — ${LABEL[r.status]}`,
    "",
    `- Video: \`${r.video}\`${r.label ? ` (${r.label})` : ""}`,
    `- Format: ${v ? `${v.width}×${v.height}, ${v.fpsRational} fps, ${r.summary.frames} frames, ${v.codec} ${v.pixFmt ?? ""}` : "no video stream"}; audio: ${r.probe.audio ? `${r.probe.audio.codec} ${r.probe.audio.sampleRate} Hz` : "none"}`,
    `- Created: ${r.createdAt}; analysis took ${(r.timingsMs.total! / 1000).toFixed(1)} s`,
    `- Style thresholds: ${r.context.styleId ?? "none"}; non-default thresholds: ${nonDefault(r).join(", ") || "none"}`,
    "",
    "> Automated technical QA only. It does not judge art direction, composition or motion quality; those need artistic review.",
    "",
    "## Checks",
    "",
    "| Check | Result | Summary |",
    "|---|---|---|",
    ...r.checks.map((c) => `| ${c.check} | ${LABEL[c.status]} | ${c.summary} |`),
    "",
  ];
  const findings = r.checks.flatMap((c) => c.issues);
  if (findings.length) {
    lines.push("## Findings", "", "| Severity | Check | Where | Finding |", "|---|---|---|---|");
    for (const i of findings) lines.push(`| ${i.severity} | ${i.check} | ${where(i, r.summary.fps)} | ${i.message.replace(/\|/g, "\\|")} |`);
    lines.push("");
  }
  lines.push("## Measurements", "");
  if (r.measurements.meanLuma !== undefined) lines.push(`- Mean luma ${r.measurements.meanLuma}; mean frame-to-frame change ${r.measurements.meanMotion}`);
  if (r.measurements.audio) {
    const a = r.measurements.audio;
    lines.push(`- Audio RMS ${a.rmsDb} dBFS, sample peak ${a.peak}${a.loudness ? `, ${a.loudness.integratedLufs} LUFS integrated, true peak ${a.loudness.truePeakDb} dBTP` : ""}`);
  }
  lines.push("");
  const art = r.artifacts;
  if (art.contactSheet) lines.push("## Contact sheet", "", `![contact sheet](${art.contactSheet})`, "");
  if (art.scenes) lines.push("## Scene thumbnails", "", `![scenes](${art.scenes})`, "");
  if (art.waveform) lines.push("## Audio waveform", "", "Shaded: silence. Red: clipping.", "", `![waveform](${art.waveform})`, "");
  return lines.join("\n");
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
const safeSrc = (p: string) => (/^[\w./-]+$/.test(p) ? p : "");

export function renderReportHtml(r: QaReport): string {
  const v = r.probe.video;
  const color: Record<QaStatus, string> = { pass: "#2f9e5b", warn: "#c58a12", fail: "#d23f3f", skipped: "#6b6b75" };
  const rows = r.checks
    .map((c) => `<tr><td>${esc(c.check)}</td><td><span class="b" style="background:${color[c.status]}">${LABEL[c.status]}</span></td><td>${esc(c.summary)}</td></tr>`)
    .join("");
  const findings = r.checks
    .flatMap((c) => c.issues)
    .map((i) => `<tr class="s-${esc(i.severity)}"><td>${esc(i.severity)}</td><td>${esc(i.check)}</td><td>${esc(where(i, r.summary.fps))}</td><td>${esc(i.message)}</td></tr>`)
    .join("");
  const img = (title: string, src?: string, note = "") =>
    src && safeSrc(src) ? `<h2>${esc(title)}</h2>${note ? `<p class="m">${esc(note)}</p>` : ""}<img src="${safeSrc(src)}" alt="${esc(title)}">` : "";
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>QA ${esc(LABEL[r.status])} — ${esc(r.video)}</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#111114;color:#e6e6ea}
main{max-width:1180px;margin:0 auto;padding:28px}
h1{font-size:24px;margin:0 0 6px}h2{font-size:18px;margin:28px 0 10px}
.m{color:#a1a1aa;margin:2px 0}.b{display:inline-block;padding:1px 8px;border-radius:4px;color:#fff;font-weight:600;font-size:12px}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #2a2a31;padding:6px 8px;text-align:left;vertical-align:top}
th{color:#a1a1aa;font-weight:500}.s-error td:first-child{color:#ff7a7a}.s-warning td:first-child{color:#f2c14e}.s-intentional td:first-child{color:#7fc8ff}
img{max-width:100%;border:1px solid #2a2a31;border-radius:4px}.note{border-left:3px solid #555;padding:4px 12px;color:#b4b4bb}
</style></head><body><main>
<h1>Technical QA <span class="b" style="background:${color[r.status]}">${LABEL[r.status]}</span></h1>
<p class="m">${esc(r.video)}${r.label ? ` · ${esc(r.label)}` : ""}</p>
<p class="m">${v ? esc(`${v.width}×${v.height} · ${v.fpsRational} fps · ${r.summary.frames} frames · ${v.codec} ${v.pixFmt ?? ""}`) : "no video stream"} · audio: ${r.probe.audio ? esc(`${r.probe.audio.codec} ${r.probe.audio.sampleRate} Hz`) : "none"}</p>
<p class="note">Automated technical QA only. It does not judge art direction, composition or motion quality; those need artistic review.</p>
<h2>Checks</h2><table><tr><th>Check</th><th>Result</th><th>Summary</th></tr>${rows}</table>
${findings ? `<h2>Findings</h2><table><tr><th>Severity</th><th>Check</th><th>Where</th><th>Finding</th></tr>${findings}</table>` : ""}
${img("Contact sheet", r.artifacts.contactSheet, "Red border: frame with an error.")}
${img("Scene thumbnails", r.artifacts.scenes)}
${img("Audio waveform", r.artifacts.waveform, "Shaded: silence. Red: clipping.")}
<p class="m">Generated ${esc(r.createdAt)} in ${(r.timingsMs.total! / 1000).toFixed(1)} s. Non-default thresholds: ${esc(nonDefault(r).join(", ") || "none")}.</p>
</main></body></html>
`;
}
