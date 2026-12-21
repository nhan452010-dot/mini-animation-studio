/**
 * Text layout: wrapping, balancing and shrink-to-fit on measured widths.
 *
 * The result positions every word and glyph run explicitly, so the browser never re-wraps text and
 * a line that was measured to fit does fit in the render. Pure: the measurer is injected.
 */
import { NO_BREAK, parseMarkup, runsToPlain, type MarkupOptions, type ParsedText, type Run, type Word } from "./markup";
import type { TextMeasurer, TextStyle } from "./types";
import { upperVi } from "./vietnamese";

/** Size of sub/superscripts and their baseline shift (em of the main size, positive = up). */
export const SCRIPT = { scale: 0.62, sub: -0.2, sup: 0.38, arrowLabel: 0.6 } as const;
/** Smallest clear space between the ink of neighbouring lines, em. */
const LINE_CLEARANCE = 0.05;
/** labelPad keeps conditions clear of both arrow heads. */
const ARROW = { min: 1.35, labelPad: 0.78, axis: 0.3, gap: 0.12, equilibriumGap: 0.21 } as const;

export interface TextPiece {
  kind: "text";
  text: string;
  /** Offset from the word's left edge, px. */
  x: number;
  width: number;
  fontSize: number;
  /** Baseline shift in px, positive = up. */
  rise: number;
}
export interface ArrowPiece {
  kind: "arrow";
  arrow: "right" | "left" | "both" | "equilibrium";
  x: number;
  width: number;
  /** Height of the arrow axis above the baseline, px. */
  rise: number;
}
export type Piece = TextPiece | ArrowPiece;

export interface LaidWord {
  /** Position in the whole text, for staggering and highlighting. */
  index: number;
  /** Source token index (one per \ce{…}); matches subtitle word timings. */
  source: number;
  plain: string;
  x: number;
  width: number;
  pieces: Piece[];
}
export interface LaidLine {
  words: LaidWord[];
  width: number;
  /** Top of the line box and baseline, px from the top of the text block. */
  top: number;
  baseline: number;
  height: number;
}
export interface TextLayout {
  lines: LaidLine[];
  fontSize: number;
  /** Widest line and total height, px. */
  width: number;
  height: number;
  /** Painted extents (diacritics, descenders) relative to the block top; may exceed 0…height when lineHeight is tight. */
  inkTop: number;
  inkBottom: number;
  wordCount: number;
  sourceCount: number;
  /** A number and its unit, or a keepTogether phrase, ended up on two lines. */
  splitsPhrase: boolean;
  overflow: { width: boolean; height: boolean; lines: boolean };
}

export interface LayoutOptions extends MarkupOptions {
  maxWidth: number;
  maxHeight?: number;
  maxLines?: number;
  /**
   * greedy: fill each line. balanced (default): same number of lines, similar widths, breaks at
   * natural points and never strands a short word. none: only explicit newlines.
   */
  wrap?: "balanced" | "greedy" | "none";
  /** Balanced mode: prefer a longer last line (usual subtitle shape). */
  bottomHeavy?: boolean;
}

export const overflows = (l: TextLayout): boolean => l.overflow.width || l.overflow.height || l.overflow.lines;

interface MeasuredWord {
  word: Word;
  plain: string;
  width: number;
  pieces: Piece[];
  /** Ink extents beyond the baseline, em. */
  up: number;
  down: number;
}

/** Lays runs out left to right in em units. */
const measureRuns = (runs: Run[], style: TextStyle, measurer: TextMeasurer): Omit<MeasuredWord, "word" | "plain"> => {
  const pieces: Piece[] = [];
  let x = 0;
  let up = 0;
  let down = 0;
  const put = (text: string, at: number, size: number, rise: number): number => {
    const width = measurer.width(text, style) * size;
    pieces.push({ kind: "text", text, x: at, width, fontSize: size, rise });
    const ink = measurer.ink(text, style);
    up = Math.max(up, rise + ink.up * size);
    down = Math.max(down, ink.down * size - rise);
    return width;
  };
  for (const run of runs) {
    if (run.kind === "text") {
      const t = style.uppercase && !run.formula ? upperVi(run.text) : run.text;
      x += run.script === "base" ? put(t, x, 1, 0) : put(t, x, SCRIPT.scale, SCRIPT[run.script]);
    } else if (run.kind === "stack") {
      const wSup = measurer.width(run.sup, style) * SCRIPT.scale;
      const wSub = measurer.width(run.sub, style) * SCRIPT.scale;
      const w = Math.max(wSup, wSub);
      put(run.sup, x + (run.align === "right" ? w - wSup : 0), SCRIPT.scale, SCRIPT.sup);
      put(run.sub, x + (run.align === "right" ? w - wSub : 0), SCRIPT.scale, SCRIPT.sub);
      x += w;
    } else {
      const label = (rs: Run[]) => measureRuns(rs, { ...style, uppercase: false }, measurer);
      const over = label(run.over);
      const under = label(run.under);
      const s = SCRIPT.arrowLabel;
      const w = Math.max(ARROW.min, Math.max(over.width, under.width) * s + ARROW.labelPad);
      pieces.push({ kind: "arrow", arrow: run.arrow, x, width: w, rise: ARROW.axis });
      const place = (l: typeof over, rise: number) => {
        for (const p of l.pieces) {
          if (p.kind !== "text") continue;
          pieces.push({ ...p, x: x + (w - l.width * s) / 2 + p.x * s, width: p.width * s, fontSize: p.fontSize * s, rise: rise + p.rise * s });
        }
        up = Math.max(up, rise + l.up * s);
        down = Math.max(down, l.down * s - rise);
      };
      const gap = run.arrow === "equilibrium" ? ARROW.equilibriumGap : ARROW.gap;
      if (over.pieces.length) place(over, ARROW.axis + gap + over.down * s);
      if (under.pieces.length) place(under, ARROW.axis - gap - under.up * s);
      x += w;
    }
  }
  return { pieces, width: x, up, down };
};

type Broken = [start: number, end: number][];

const breakGreedy = (widths: number[], space: number, max: number): Broken => {
  const lines: Broken = [];
  let start = 0;
  let w = 0;
  widths.forEach((ww, i) => {
    if (i > start && w + space + ww > max + 1e-6) {
      lines.push([start, i]);
      start = i;
      w = ww;
    } else w = i === start ? ww : w + space + ww;
  });
  if (widths.length) lines.push([start, widths.length]);
  return lines;
};

/** Best split into exactly `count` lines by dynamic programming over line ends. */
const breakBalanced = (widths: number[], costs: number[], space: number, max: number, count: number, bottomHeavy: boolean): Broken => {
  const n = widths.length;
  const prefix = [0];
  widths.forEach((w) => prefix.push(prefix[prefix.length - 1] + w));
  const width = (a: number, b: number) => prefix[b] - prefix[a] + space * (b - a - 1);
  const target = width(0, n) / count;
  // cost[k][j]: first k lines cover words 0…j
  const cost = Array.from({ length: count + 1 }, () => new Array<number>(n + 1).fill(Infinity));
  const from = Array.from({ length: count + 1 }, () => new Array<number>(n + 1).fill(-1));
  cost[0][0] = 0;
  for (let k = 1; k <= count; k++) {
    for (let j = k; j <= n; j++) {
      for (let i = j - 1; i >= k - 1; i--) {
        const w = width(i, j);
        if (w > max + 1e-6 && j - i > 1) break;
        if (cost[k - 1][i] === Infinity) continue;
        const rag = ((w - target) / max) ** 2 * 100;
        // A small nudge: decides between near-equal splits without fighting the balance.
        const shape = bottomHeavy && count > 1 ? (k === count ? -1 : k === 1 ? 1 : 0) * ((w - target) / max) * 12 : 0;
        const c = cost[k - 1][i] + rag + shape + (i > 0 ? costs[i] : 0);
        if (c < cost[k][j]) {
          cost[k][j] = c;
          from[k][j] = i;
        }
      }
    }
  }
  const lines: Broken = [];
  for (let k = count, j = n; k > 0; k--) {
    const i = from[k][j];
    lines.unshift([i, j]);
    j = i;
  }
  return lines;
};

export function layoutText(content: string | ParsedText, style: TextStyle, measurer: TextMeasurer, options: LayoutOptions): TextLayout {
  const parsed = typeof content === "string" ? parseMarkup(content, options) : content;
  const { maxWidth, maxHeight = Infinity, maxLines = Infinity, wrap = "balanced", bottomHeavy = false } = options;
  const fs = style.fontSize;
  const m = measurer.metrics(style);
  const space = measurer.width(" ", style);
  const tracking = style.letterSpacing ?? 0;
  const maxEm = maxWidth / fs;

  // 1. Break every paragraph into lines.
  const rows: { words: MeasuredWord[]; up: number; down: number }[] = [];
  let splitsPhrase = false;
  for (const para of parsed.paragraphs) {
    const words: MeasuredWord[] = para.map((word) => ({ word, plain: runsToPlain(word.runs), ...measureRuns(word.runs, style, measurer) }));
    const widths = words.map((w) => w.width);
    const costs = words.map((w) => w.word.breakCost);
    const splits = (b: Broken) => b.some(([start], i) => i > 0 && costs[start] >= NO_BREAK);
    let broken: Broken;
    if (wrap === "none" || words.length === 0) broken = [[0, words.length]];
    else {
      broken = breakGreedy(widths, space, maxEm);
      if (wrap === "balanced") {
        const count = broken.length;
        broken = breakBalanced(widths, costs, space, maxEm, count, bottomHeavy);
        // Rather one more line than "300 / km", when the caller has room for it.
        if (splits(broken) && count < words.length && rows.length + count < maxLines) {
          const more = breakBalanced(widths, costs, space, maxEm, count + 1, bottomHeavy);
          if (!splits(more)) broken = more;
        }
      }
    }
    splitsPhrase ||= splits(broken);
    for (const [start, end] of broken) {
      const slice = words.slice(start, end);
      rows.push({ words: slice, up: Math.max(0, ...slice.map((w) => w.up)), down: Math.max(0, ...slice.map((w) => w.down)) });
    }
  }

  // 2. Baseline distance: the style's, or more when "Ậ" would touch "Ế" on the next line. One value
  //    for the whole block keeps the rhythm even.
  const pitch = rows.reduce((v, r, i) => (i ? Math.max(v, rows[i - 1].down + r.up + LINE_CLEARANCE) : v), style.lineHeight);
  const baselineInLine = (pitch - (m.ascent + m.descent)) / 2 + m.ascent;

  // 3. Positions in px.
  let index = 0;
  let inkTop = Infinity;
  let inkBottom = -Infinity;
  const lines = rows.map((row, i): LaidLine => {
    const top = i * pitch * fs;
    const baseline = top + baselineInLine * fs;
    let x = 0;
    const words = row.words.map((w): LaidWord => {
      const at = x;
      x += w.width + space;
      return {
        index: index++,
        source: w.word.source,
        plain: w.plain,
        x: at * fs,
        width: w.width * fs,
        pieces: w.pieces.map((p) =>
          p.kind === "text"
            ? { ...p, x: p.x * fs, width: p.width * fs, fontSize: p.fontSize * fs, rise: p.rise * fs }
            : { ...p, x: p.x * fs, width: p.width * fs, rise: p.rise * fs },
        ),
      };
    });
    if (words.length) {
      inkTop = Math.min(inkTop, baseline - row.up * fs);
      inkBottom = Math.max(inkBottom, baseline + row.down * fs);
    }
    return { words, width: words.length ? Math.max(0, (x - space - tracking) * fs) : 0, top, baseline, height: pitch * fs };
  });
  const height = rows.length * pitch * fs;
  const width = lines.reduce((v, l) => Math.max(v, l.width), 0);
  return {
    lines,
    fontSize: fs,
    width,
    height,
    inkTop: Number.isFinite(inkTop) ? inkTop : 0,
    inkBottom: Number.isFinite(inkBottom) ? inkBottom : height,
    wordCount: index,
    sourceCount: parsed.sourceCount,
    splitsPhrase,
    overflow: { width: width > maxWidth + 0.5, height: height > maxHeight + 0.5, lines: lines.length > maxLines },
  };
}

export interface FitOptions extends LayoutOptions {
  /** Never go below this size; the result then reports its overflow. */
  minFontSize: number;
}

/**
 * Largest size between minFontSize and style.fontSize (0.5 px steps) at which the text fits its
 * box. Shrinks further rather than split a phrase; splits it only when no allowed size avoids that.
 */
export function fitText(content: string | ParsedText, style: TextStyle, measurer: TextMeasurer, options: FitOptions): TextLayout {
  const parsed = typeof content === "string" ? parseMarkup(content, options) : content;
  const at = (fontSize: number) => layoutText(parsed, { ...style, fontSize }, measurer, options);
  const search = (ok: (l: TextLayout) => boolean): TextLayout | null => {
    const full = at(style.fontSize);
    if (ok(full)) return full;
    if (options.minFontSize >= style.fontSize) return null;
    let best = at(options.minFontSize);
    if (!ok(best)) return null;
    let lo = Math.ceil(options.minFontSize * 2);
    let hi = Math.floor(style.fontSize * 2);
    while (lo < hi) {
      const mid = Math.ceil((lo + hi) / 2);
      const l = at(mid / 2);
      if (ok(l)) {
        best = l;
        lo = mid;
      } else hi = mid - 1;
    }
    return best;
  };
  return search((l) => !overflows(l) && !l.splitsPhrase) ?? search((l) => !overflows(l)) ?? at(Math.min(options.minFontSize, style.fontSize));
}

/** One size for a set of texts (subtitle track, list items): the largest at which all of them fit. */
export function fitTextGroup(contents: readonly (string | ParsedText)[], style: TextStyle, measurer: TextMeasurer, options: FitOptions): TextLayout[] {
  const parsed = contents.map((c) => (typeof c === "string" ? parseMarkup(c, options) : c));
  const size = parsed.reduce((s, c) => Math.min(s, fitText(c, style, measurer, options).fontSize), style.fontSize);
  return parsed.map((c) => layoutText(c, { ...style, fontSize: size }, measurer, options));
}
