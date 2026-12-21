/**
 * Inline markup shared by every text component:
 *
 *   plain text        "Khí CO₂ và m²"      Unicode sub/superscripts become real sub/superscripts
 *   chemistry         "\ce{2H2 + O2 ->[t°] 2H2O}"   a practical subset of mhchem
 *   maths / physics   "\m{E = 6,626 \times 10^{-34} J.s}"   scripts and named symbols
 *
 * parseMarkup() returns words made of runs; layout.ts measures and wraps them.
 */
import { bindsToNext, isNumberWithUnit, normalizeText, pauseAfter } from "./vietnamese";

export interface TextRun {
  kind: "text";
  text: string;
  script: "base" | "sub" | "sup";
  /** Part of a formula: never uppercased. */
  formula?: boolean;
}
/** Superscript above subscript: isotopes (right-aligned) and x_i^2 (left-aligned). */
export interface StackRun {
  kind: "stack";
  sup: string;
  sub: string;
  align: "left" | "right";
}
/** Reaction arrow, drawn as a shape so it stretches with its conditions and needs no font glyph. */
export interface ArrowRun {
  kind: "arrow";
  arrow: "right" | "left" | "both" | "equilibrium";
  over: Run[];
  under: Run[];
}
export type Run = TextRun | StackRun | ArrowRun;

export interface Word {
  runs: Run[];
  /** Cost of a line break before this word: 0 neutral, negative preferred, ≥ NO_BREAK avoided. */
  breakCost: number;
  /** Index of the whitespace-separated source token (a whole \ce{…} is one token). */
  source: number;
}

export interface ParsedText {
  /** Paragraphs separated by "\n"; each one starts a new line. */
  paragraphs: Word[][];
  sourceCount: number;
}

export const NO_BREAK = 1000;
const COST = { bindsToNext: 12, clause: -6, sentence: -10, relation: 8, operator: 14 };

const SUBS = "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₙₓ";
const SUBS_ASCII = "0123456789+−=()nx";
const SUPS = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ";
const SUPS_ASCII = "0123456789+−=()ni";

const text = (t: string, script: TextRun["script"] = "base", formula = false): TextRun =>
  formula ? { kind: "text", text: t, script, formula } : { kind: "text", text: t, script };

/** Joins neighbouring runs of the same kind so kerning inside words is kept. */
const pushRun = (runs: Run[], run: Run): void => {
  const last = runs[runs.length - 1];
  if (run.kind === "text" && last?.kind === "text" && last.script === run.script && !!last.formula === !!run.formula) last.text += run.text;
  else if (run.kind !== "text" || run.text) runs.push(run.kind === "text" ? { ...run } : run);
};

const plainRuns = (t: string): Run[] => {
  const runs: Run[] = [];
  for (const ch of t) {
    const sub = SUBS.indexOf(ch);
    const sup = SUPS.indexOf(ch);
    if (sub >= 0) pushRun(runs, text(SUBS_ASCII[sub], "sub"));
    else if (sup >= 0) pushRun(runs, text(SUPS_ASCII[sup], "sup"));
    else pushRun(runs, text(ch));
  }
  return runs;
};

/** Index just after the bracket that closes the one at `open`. */
const closing = (s: string, open: number): number => {
  const [o, c] = s[open] === "[" ? ["[", "]"] : ["{", "}"];
  let depth = 0;
  for (let i = open; i < s.length; i++) {
    if (s[i] === o) depth++;
    else if (s[i] === c && --depth === 0) return i + 1;
  }
  throw new Error(`Typography markup: unclosed "${o}" in "${s}"`);
};

const minus = (s: string): string => s.replace(/-/g, "−");

/** Combines "^a_b" / "_b^a" into one stack; otherwise appends the script. */
const pushScript = (runs: Run[], script: "sub" | "sup", value: string, stack: StackRun["align"] | null): void => {
  const last = runs[runs.length - 1];
  if (stack && last?.kind === "text" && last.script !== "base" && last.script !== script) {
    runs.pop();
    runs.push({ kind: "stack", align: stack, sup: script === "sup" ? value : last.text, sub: script === "sub" ? value : last.text });
  } else pushRun(runs, text(value, script, true));
};

// --- chemistry -------------------------------------------------------------------------------

const ARROWS: [string, ArrowRun["arrow"]][] = [
  ["<=>", "equilibrium"],
  ["<->", "both"],
  ["->", "right"],
  ["<-", "left"],
];

const chemSpecies = (s: string): Run[] => {
  if (s === "^") return [text("↑", "base", true)];
  if (s === "v") return [text("↓", "base", true)];
  const runs: Run[] = [];
  let i = 0;
  let prev: "start" | "atom" | "count" | "coef" | "other" = "start";
  while (i < s.length) {
    const rest = s.slice(i);
    if ((s[i] === "^" || s[i] === "_") && i + 1 < s.length) {
      const script = s[i] === "^" ? "sup" : "sub";
      let value: string;
      if (s[i + 1] === "{") {
        const end = closing(s, i + 1);
        value = s.slice(i + 2, end - 1);
        i = end;
      } else {
        value = /^(?:\d*[+\-−]|\d+|[A-Za-z])/.exec(s.slice(i + 1))?.[0] ?? "";
        if (!value) throw new Error(`Typography markup: "${s[i]}" without a value in \\ce{${s}}`);
        i += 1 + value.length;
      }
      // Mass over atomic number only before the symbol; charges stay after the count (SO₄²⁻).
      const leading = runs.every((r) => r.kind === "text" && r.script !== "base");
      pushScript(runs, script, minus(value), leading ? "right" : null);
      prev = leading ? "start" : "atom";
      continue;
    }
    const digits = /^\d+/.exec(rest)?.[0];
    if (digits) {
      const isCount: boolean = prev === "atom";
      pushRun(runs, text(digits, isCount ? "sub" : "base", true));
      prev = isCount ? "count" : "coef";
      i += digits.length;
      continue;
    }
    const ch = s[i];
    const last = i === s.length - 1;
    if ((ch === "." || ch === "*" || ch === "·") && (prev === "count" || prev === "atom") && !last) {
      pushRun(runs, text("·", "base", true));
      prev = "other";
    } else if (/[+\-−]/.test(ch) && last && (prev === "atom" || prev === "count")) {
      pushRun(runs, text(minus(ch), "sup", true));
    } else {
      const mapped = ch === "#" ? "≡" : ch === "-" ? "–" : ch;
      pushRun(runs, text(mapped, "base", true));
      prev = /[\p{L})\]]/u.test(ch) ? "atom" : "other";
    }
    i++;
  }
  return runs;
};

const chemLabel = (s: string): Run[] => {
  const runs: Run[] = [];
  s.trim().split(/\s+/).filter(Boolean).forEach((part, i) => {
    if (i) pushRun(runs, text("\u00a0", "base", true));
    chemSpecies(part).forEach((r) => pushRun(runs, r));
  });
  return runs;
};

type Atom = { runs: Run[]; op: "none" | "relation" | "operator" };

const parseChem = (body: string): Atom[] => {
  const atoms: Atom[] = [];
  let i = 0;
  while (i < body.length) {
    if (/\s/.test(body[i])) { i++; continue; }
    const arrow = ARROWS.find(([sym]) => body.startsWith(sym, i));
    if (arrow) {
      i += arrow[0].length;
      const labels: Run[][] = [];
      while (labels.length < 2 && body[i] === "[") {
        const end = closing(body, i);
        labels.push(chemLabel(body.slice(i + 1, end - 1)));
        i = end;
      }
      atoms.push({ runs: [{ kind: "arrow", arrow: arrow[1], over: labels[0] ?? [], under: labels[1] ?? [] }], op: "relation" });
      continue;
    }
    let j = i;
    while (j < body.length && !/\s/.test(body[j])) {
      if (j > i && ARROWS.some(([sym]) => body.startsWith(sym, j))) break;
      j = body[j] === "{" ? closing(body, j) : j + 1;
    }
    const s = body.slice(i, j);
    atoms.push(s === "+" ? { runs: [text("+", "base", true)], op: "operator" } : { runs: chemSpecies(s), op: "none" });
    i = j;
  }
  return atoms;
};

// --- maths -----------------------------------------------------------------------------------

export const MATH_SYMBOLS: Readonly<Record<string, string>> = {
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ε", zeta: "ζ", eta: "η", theta: "θ", kappa: "κ", lambda: "λ",
  mu: "μ", nu: "ν", xi: "ξ", pi: "π", rho: "ρ", sigma: "σ", tau: "τ", phi: "φ", chi: "χ", psi: "ψ", omega: "ω",
  Gamma: "Γ", Delta: "Δ", Theta: "Θ", Lambda: "Λ", Pi: "Π", Sigma: "Σ", Phi: "Φ", Psi: "Ψ", Omega: "Ω",
  times: "×", cdot: "·", div: "÷", pm: "±", approx: "≈", ne: "≠", leq: "≤", geq: "≥", ll: "≪", gg: "≫", equiv: "≡",
  propto: "∝", infty: "∞", partial: "∂", nabla: "∇", sum: "∑", prod: "∏", int: "∫", sqrt: "√", in: "∈", to: "→",
  rightleftharpoons: "⇌", degree: "°", prime: "′", hbar: "ℏ", angstrom: "Å",
};
const RELATIONS = new Set(["=", "≈", "≠", "≤", "≥", "≪", "≫", "≡", "∝", "→", "<", ">", "⇌"]);
const OPERATORS = new Set(["+", "−", "×", "·", "÷", "±"]);

/**
 * Spacing follows TeX: the space that ends a command is dropped (\Delta T → ΔT) and named
 * operators get space on both sides, except a sign in front of its operand (\ne \pm 1 → ≠ ±1).
 */
const mathSymbols = (body: string): string => {
  let out = "";
  let at = 0;
  for (const m of body.matchAll(/\\([A-Za-z]+)\s*/g)) {
    const sym = MATH_SYMBOLS[m[1]];
    if (!sym) throw new Error(`Typography markup: unknown symbol "\\${m[1]}"`);
    out += body.slice(at, m.index);
    at = m.index + m[0].length;
    const before = out.trimEnd().slice(-1);
    const isSign = sym === "±" && (!before || /[{(]/.test(before) || RELATIONS.has(before));
    const spaced = !isSign && (RELATIONS.has(sym) || OPERATORS.has(sym));
    // "\lambda = 5": the space belongs to "=", not to the command.
    const keepSpace = /\s$/.test(m[0]) && /^[=+\-<>]/.test(body.slice(at));
    out += spaced ? ` ${sym} ` : keepSpace ? `${sym} ` : sym;
  }
  return minus(out + body.slice(at));
};

const parseMath = (body: string): Atom[] => {
  const s = mathSymbols(body);
  const atoms: Atom[] = [];
  let i = 0;
  while (i < s.length) {
    if (/\s/.test(s[i])) { i++; continue; }
    const runs: Run[] = [];
    while (i < s.length && !/\s/.test(s[i])) {
      if ((s[i] === "^" || s[i] === "_") && i + 1 < s.length) {
        const script = s[i] === "^" ? "sup" : "sub";
        let value = s[i + 1];
        if (value === "{") {
          const end = closing(s, i + 1);
          value = s.slice(i + 2, end - 1);
          if (/[\^_{}]/.test(value)) throw new Error(`Typography markup: nested scripts are not supported in \\m{${body}}`);
          i = end;
        } else i += 2;
        pushScript(runs, script, value, "left");
      } else pushRun(runs, text(s[i++], "base", true));
    }
    const only = runs.length === 1 && runs[0].kind === "text" ? runs[0].text : "";
    atoms.push({ runs, op: RELATIONS.has(only) ? "relation" : OPERATORS.has(only) ? "operator" : "none" });
  }
  return atoms;
};

// --- words -----------------------------------------------------------------------------------

type Segment = { type: "plain" | "ce" | "m"; body: string };

const splitSegments = (s: string): Segment[] => {
  const out: Segment[] = [];
  const re = /\\(ce|m)\{/g;
  let at = 0;
  for (let m = re.exec(s); m; m = re.exec(s)) {
    if (m.index > at) out.push({ type: "plain", body: s.slice(at, m.index) });
    const end = closing(s, m.index + m[0].length - 1);
    out.push({ type: m[1] as "ce" | "m", body: s.slice(m.index + m[0].length, end - 1) });
    at = re.lastIndex = end;
  }
  if (at < s.length) out.push({ type: "plain", body: s.slice(at) });
  return out;
};

/** Splits at whitespace outside \ce{…} and \m{…}: the unit of subtitle timing. */
export const splitTokens = (s: string): string[] => {
  const out: string[] = [];
  let cur = "";
  for (const seg of splitSegments(normalizeText(s))) {
    if (seg.type !== "plain") {
      cur += `\\${seg.type}{${seg.body}}`;
      continue;
    }
    const parts = seg.body.split(/[ \t\n]+/);
    parts.forEach((p, i) => {
      if (i) {
        if (cur) out.push(cur);
        cur = "";
      }
      cur += p;
    });
  }
  if (cur) out.push(cur);
  return out;
};

export interface MarkupOptions {
  /** Compound words or names kept on one line, e.g. ["quang hợp", "Trái Đất"]. Case-insensitive. */
  keepTogether?: readonly string[];
}

export function parseMarkup(source: string, { keepTogether = [] }: MarkupOptions = {}): ParsedText {
  const paragraphs: Word[][] = [];
  let sourceIndex = -1;
  for (const para of normalizeText(source).split("\n")) {
    const words: Word[] = [];
    let open = false; // the next run continues the current word
    for (const seg of splitSegments(para)) {
      if (seg.type === "plain") {
        seg.body.split(/[ \t]+/).forEach((part, i) => {
          if (i) open = false;
          if (!part) return;
          if (!open) words.push({ runs: [], breakCost: 0, source: ++sourceIndex });
          plainRuns(part).forEach((r) => pushRun(words[words.length - 1].runs, r));
          open = true;
        });
        continue;
      }
      const atoms = seg.type === "ce" ? parseChem(seg.body) : parseMath(seg.body);
      atoms.forEach((atom, i) => {
        if (i === 0 && open) atom.runs.forEach((r) => pushRun(words[words.length - 1].runs, r));
        else {
          if (i === 0) sourceIndex++;
          const breakCost = i === 0 ? 0 : atom.op === "relation" ? COST.relation : atom.op === "operator" ? COST.operator : NO_BREAK;
          words.push({ runs: atom.runs.reduce<Run[]>((a, r) => (pushRun(a, r), a), []), breakCost, source: sourceIndex });
        }
      });
      open = atoms.length > 0;
    }
    applyBreakCosts(words, keepTogether);
    paragraphs.push(words);
  }
  return { paragraphs, sourceCount: sourceIndex + 1 };
}

const applyBreakCosts = (words: Word[], keepTogether: readonly string[]): void => {
  const plain = words.map((w) => runsToPlain(w.runs));
  for (let i = 1; i < words.length; i++) {
    if (words[i].source === words[i - 1].source) continue; // inside one formula
    if (isNumberWithUnit(plain[i - 1], plain[i])) words[i].breakCost = NO_BREAK;
    else if (bindsToNext(plain[i - 1])) words[i].breakCost = COST.bindsToNext;
    else {
      const pause = pauseAfter(plain[i - 1]);
      words[i].breakCost = pause === "none" ? 0 : COST[pause];
    }
  }
  const norm = plain.map((p) => p.toLocaleLowerCase("vi").replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, ""));
  for (const phrase of keepTogether) {
    const parts = normalizeText(phrase).toLocaleLowerCase("vi").split(/\s+/).filter(Boolean);
    if (parts.length < 2) continue;
    for (let i = 0; i + parts.length <= norm.length; i++) {
      if (parts.every((p, k) => norm[i + k] === p)) for (let k = 1; k < parts.length; k++) words[i + k].breakCost = NO_BREAK;
    }
  }
};

// --- plain text ------------------------------------------------------------------------------

const toUnicode = (s: string, script: "sub" | "sup"): string => {
  const [from, to] = script === "sub" ? [SUBS_ASCII, SUBS] : [SUPS_ASCII, SUPS];
  const chars = Array.from(s);
  if (chars.every((c) => from.includes(c))) return chars.map((c) => to[from.indexOf(c)]).join("");
  return `${script === "sub" ? "_" : "^"}${chars.length > 1 ? `(${s})` : s}`;
};

const ARROW_TEXT: Record<ArrowRun["arrow"], string> = { right: "→", left: "←", both: "↔", equilibrium: "⇌" };

export function runsToPlain(runs: Run[]): string {
  return runs
    .map((r) => {
      if (r.kind === "stack") return toUnicode(r.sup, "sup") + toUnicode(r.sub, "sub");
      if (r.kind === "arrow") {
        const label = [r.over, r.under].filter((l) => l.length).map(runsToPlain).join("; ").replace(/\u00a0/g, " ");
        return ARROW_TEXT[r.arrow] + (label ? `(${label})` : "");
      }
      return r.script === "base" ? r.text : toUnicode(r.text, r.script);
    })
    .join("");
}

/** "Khí \ce{CO2}" → "Khí CO₂"; used for SRT/VTT files, reading speed and accessibility labels. */
export const markupToPlain = (source: string): string =>
  parseMarkup(source).paragraphs.map((p) => p.map((w) => runsToPlain(w.runs)).join(" ")).join("\n");
