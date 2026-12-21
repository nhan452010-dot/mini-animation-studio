import type { FontStyle, TextMeasurer } from "./types";

export interface NumberCell {
  text: string;
  /** em from the left edge of the number. */
  x: number;
}

/** Places each digit centred in a cell as wide as the widest digit; other text keeps its width. */
export function layoutNumber(text: string, style: FontStyle, measurer: TextMeasurer): { cells: NumberCell[]; width: number } {
  const digit = Math.max(...Array.from("0123456789", (d) => measurer.width(d, style)));
  const cells: NumberCell[] = [];
  let x = 0;
  for (const part of text.match(/\d|\D+/g) ?? []) {
    const w = measurer.width(part, style);
    const isDigit = /\d/.test(part);
    cells.push({ text: part, x: isDigit ? x + (digit - w) / 2 : x });
    x += isDigit ? digit : w;
  }
  return { cells, width: x };
}
