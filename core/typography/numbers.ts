/**
 * Number formatting for Vietnamese and English output. Own implementation: the result must not
 * depend on the ICU data of the render browser.
 */
import { MINUS } from "./symbols";

export type NumberLocale = "vi" | "en";
export interface NumberFormat {
  /** vi: 1.234,5 (default) · en: 1,234.5 */
  locale?: NumberLocale;
  /** Digits after the decimal separator, always shown. Default 0. */
  decimals?: number;
  grouping?: boolean;
  /** plain (default) · compact: "2,5 triệu" · scientific: "6,022 \times 10^{23}" as \m{…} markup */
  notation?: "plain" | "compact" | "scientific";
  /** Shows "+" on positive values. */
  signed?: boolean;
  prefix?: string;
  suffix?: string;
}

const SEPARATORS: Record<NumberLocale, { group: string; decimal: string }> = {
  vi: { group: ".", decimal: "," },
  en: { group: ",", decimal: "." },
};
const COMPACT: Record<NumberLocale, [number, string][]> = {
  vi: [[1e9, " tỷ"], [1e6, " triệu"], [1e3, " nghìn"]],
  en: [[1e9, "B"], [1e6, "M"], [1e3, "K"]],
};

const fixed = (abs: number, decimals: number, f: NumberFormat): string => {
  const { group, decimal } = SEPARATORS[f.locale ?? "vi"];
  if (abs >= 1e21) throw new RangeError(`formatNumber: ${abs} is too large for plain notation; use "scientific".`);
  const [int, frac] = abs.toFixed(decimals).split(".");
  const grouped = f.grouping === false ? int : int.replace(/\B(?=(\d{3})+$)/g, group);
  return frac ? grouped + decimal + frac : grouped;
};

export function formatNumber(value: number, f: NumberFormat = {}): string {
  if (!Number.isFinite(value)) throw new RangeError(`formatNumber: ${value} is not a finite number.`);
  const decimals = f.decimals ?? 0;
  const abs = Math.abs(value);
  let body: string;
  let isZero = Number(abs.toFixed(Math.min(100, decimals))) === 0;
  if (f.notation === "scientific") {
    const [mantissa, exponent] = abs.toExponential(decimals).split("e");
    body = `\\m{${mantissa.replace(".", SEPARATORS[f.locale ?? "vi"].decimal)} \\times 10^{${Number(exponent)}}}`;
    isZero = abs === 0;
  } else if (f.notation === "compact") {
    // Compare after rounding, so 999.999 becomes "1 triệu" and not "1.000 nghìn".
    const units = COMPACT[f.locale ?? "vi"];
    let i = units.findIndex(([size]) => abs >= size);
    if (i > 0 && Number((abs / units[i][0]).toFixed(decimals)) >= 1000) i--;
    if (i < 0 && Number(abs.toFixed(decimals)) >= 1000) i = units.length - 1;
    body = i < 0 ? fixed(abs, decimals, f) : fixed(abs / units[i][0], decimals, f) + units[i][1];
    if (i >= 0) isZero = false;
  } else body = fixed(abs, decimals, f);
  const sign = isZero ? "" : value < 0 ? MINUS : f.signed ? "+" : "";
  return `${f.prefix ?? ""}${sign}${body}${f.suffix ?? ""}`;
}
