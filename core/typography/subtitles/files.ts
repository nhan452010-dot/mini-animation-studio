/** SubRip (.srt) and WebVTT (.vtt) import/export. */
import { markupToPlain } from "../markup";
import { normalizeText } from "../vietnamese";
import type { Cue } from "./types";

const TIME = /(?:(\d+):)?(\d{1,2}):(\d{1,2})[.,](\d{1,3})/;
const RANGE = new RegExp(`^\\s*${TIME.source}\\s*-->\\s*${TIME.source}`);

const seconds = (h: string | undefined, m: string, s: string, ms: string): number =>
  Number(h ?? 0) * 3600 + Number(m) * 60 + Number(s) + Number(ms.padEnd(3, "0")) / 1000;

const ENTITIES: Record<string, string> = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&nbsp;": "\u00a0", "&lrm;": "", "&rlm;": "" };

function parseBlocks(source: string, format: "SRT" | "VTT"): Cue[] {
  const cues: Cue[] = [];
  for (const block of normalizeText(source.replace(/^\uFEFF/, "")).split(/\n[ \t]*\n+/)) {
    const lines = block.split("\n").filter((l) => l.trim());
    if (!lines.length || (format === "VTT" && /^(WEBVTT|NOTE|STYLE|REGION)\b/.test(lines[0]))) continue;
    const at = lines.findIndex((l) => l.includes("-->"));
    const m = at >= 0 ? RANGE.exec(lines[at]) : null;
    if (!m || at > 1) throw new Error(`${format}: expected a time range in this block:\n${block}`);
    const start = seconds(m[1], m[2], m[3], m[4]);
    const end = seconds(m[5], m[6], m[7], m[8]);
    if (end <= start) throw new Error(`${format}: cue ends before it starts: ${lines[at]}`);
    let text = lines.slice(at + 1).map((l) => l.trim()).join("\n");
    // Only real tags: "<b>", "</i>", "<c.yellow>", "<00:01.000>", "{\an8}". "a < b" stays.
    text = text.replace(/<\/?(?:[a-z][^<>\n]*|\d[\d:.]*)>/gi, "").replace(/\{\\[^}]*\}/g, "");
    if (format === "VTT") text = text.replace(/&(?:amp|lt|gt|nbsp|lrm|rlm);/g, (e) => ENTITIES[e]);
    if (text) cues.push({ start, end, text });
  }
  return cues;
}

export const parseSrt = (source: string): Cue[] => parseBlocks(source, "SRT");
export const parseVtt = (source: string): Cue[] => parseBlocks(source, "VTT");

const stamp = (t: number, separator: "," | "."): string => {
  const ms = Math.max(0, Math.round(t * 1000));
  const p = (v: number, n = 2) => String(v).padStart(n, "0");
  return `${p(Math.floor(ms / 3_600_000))}:${p(Math.floor(ms / 60_000) % 60)}:${p(Math.floor(ms / 1000) % 60)}${separator}${p(ms % 1000, 3)}`;
};

/** Formulas are written with Unicode sub/superscripts (CO₂), which players can show. */
export const toSrt = (cues: readonly Cue[]): string =>
  cues.map((c, i) => `${i + 1}\n${stamp(c.start, ",")} --> ${stamp(c.end, ",")}\n${markupToPlain(c.text)}\n`).join("\n");

export const toVtt = (cues: readonly Cue[]): string =>
  `WEBVTT\n\n${cues
    .map((c) => `${stamp(c.start, ".")} --> ${stamp(c.end, ".")}\n${markupToPlain(c.text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")}\n`)
    .join("\n")}`;
