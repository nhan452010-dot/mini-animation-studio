/**
 * Node-only: reads the character map of WOFF2 files, to prove that a font set can draw a text
 * before anything is rendered. A missing glyph is otherwise silently taken from a system font.
 */
import { readFileSync } from "node:fs";
import { brotliDecompressSync } from "node:zlib";
import type { FontFaceSpec } from "../font-loading";

// Table tags in the order fixed by the WOFF2 specification, section 5.2; 63 = tag follows.
const TAGS =
  "cmap head hhea hmtx maxp name OS/2 post cvt  fpgm glyf loca prep CFF  VORG EBDT EBLC gasp hdmx kern LTSH PCLT VDMX vhea vmtx BASE GDEF GPOS GSUB EBSC JSTF MATH CBDT CBLC COLR CPAL SVG  sbix acnt avar bdat bloc bsln cvar fdsc feat fmtx fvar gvar hsty just lcar mort morx opbd prop trak Zapf Silf Glat Gloc Feat Sill";
const tagAt = (i: number) => TAGS.slice(i * 5, i * 5 + 4);

function cmapTable(file: Buffer): Buffer {
  if (file.toString("latin1", 0, 4) !== "wOF2") throw new Error("Not a WOFF2 file.");
  const numTables = file.readUInt16BE(12);
  const compressedSize = file.readUInt32BE(20);
  let p = 48;
  const base128 = () => {
    let v = 0;
    for (let i = 0; i < 5; i++) {
      const b = file[p++];
      v = v * 128 + (b & 0x7f);
      if (!(b & 0x80)) return v;
    }
    throw new Error("Invalid WOFF2 table directory.");
  };
  let offset = 0;
  let cmap: [number, number] | null = null;
  for (let i = 0; i < numTables; i++) {
    const flags = file[p++];
    const known = flags & 0x3f;
    let tag = tagAt(known);
    if (known === 63) {
      tag = file.toString("latin1", p, p + 4);
      p += 4;
    }
    let length = base128();
    const version = flags >> 6;
    // glyf/loca are transformed unless version 3; other tables only when version ≠ 0.
    if (tag === "glyf" || tag === "loca" ? version !== 3 : version !== 0) length = base128();
    if (tag === "cmap") cmap = [offset, length];
    offset += length;
  }
  if (!cmap) throw new Error("Font has no cmap table.");
  return brotliDecompressSync(file.subarray(p, p + compressedSize)).subarray(cmap[0], cmap[0] + cmap[1]);
}

/** Every code point the font file has a glyph for. */
export function fontCodePoints(path: string): Set<number> {
  const t = cmapTable(readFileSync(path));
  const out = new Set<number>();
  const subtables = t.readUInt16BE(2);
  for (let i = 0; i < subtables; i++) {
    const at = t.readUInt32BE(4 + i * 8 + 4);
    const format = t.readUInt16BE(at);
    if (format === 12) {
      const groups = t.readUInt32BE(at + 12);
      for (let g = 0; g < groups; g++) {
        const o = at + 16 + g * 12;
        for (let c = t.readUInt32BE(o); c <= t.readUInt32BE(o + 4); c++) out.add(c);
      }
    } else if (format === 4) {
      const segX2 = t.readUInt16BE(at + 6);
      const ends = at + 14;
      const starts = ends + segX2 + 2;
      const deltas = starts + segX2;
      const ranges = deltas + segX2;
      for (let s = 0; s < segX2; s += 2) {
        const rangeOffset = t.readUInt16BE(ranges + s);
        for (let c = t.readUInt16BE(starts + s); c <= t.readUInt16BE(ends + s) && c !== 0xffff; c++) {
          const direct = rangeOffset === 0;
          const g = direct ? c : t.readUInt16BE(ranges + s + rangeOffset + 2 * (c - t.readUInt16BE(starts + s)));
          if (g !== 0 && ((g + t.readUInt16BE(deltas + s)) & 0xffff) !== 0) out.add(c);
        }
      }
    }
  }
  return out;
}

const parseRange = (range: string): [number, number][] =>
  range.split(",").map((part) => {
    const [a, b] = part.trim().replace(/^U\+/i, "").split("-");
    return [parseInt(a, 16), parseInt(b ?? a, 16)];
  });

/**
 * Characters of `chars` that no face of `family` list can draw at `weight`, taking unicodeRange
 * into account. `resolve` maps a face URL to a file path.
 */
export function missingCharacters(
  faces: readonly FontFaceSpec[],
  chars: Iterable<string>,
  { families, weight, style = "normal", resolve }: { families?: readonly string[]; weight: number; style?: "normal" | "italic"; resolve: (url: string) => string },
): string[] {
  const usable = faces.filter((f) => {
    const [lo, hi = lo] = f.weight.split(" ").map(Number);
    return (!families || families.includes(f.family)) && (f.style ?? "normal") === style && weight >= lo && weight <= hi;
  });
  const maps = usable.map((f) => ({ points: fontCodePoints(resolve(f.url)), range: f.unicodeRange ? parseRange(f.unicodeRange) : null }));
  const has = (cp: number) => maps.some((m) => m.points.has(cp) && (!m.range || m.range.some(([a, b]) => cp >= a && cp <= b)));
  return [...new Set(chars)].filter((ch) => ![...ch].every((c) => has(c.codePointAt(0)!)));
}
