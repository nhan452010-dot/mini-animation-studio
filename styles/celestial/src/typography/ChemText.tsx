import React from "react";

/**
 * Renders chemical notation with real subscripts/superscripts, independent of font Unicode coverage.
 * - Digits right after an element symbol or ")" become subscripts: C6H12O6 → C₆H₁₂O₆.
 * - Digits at the start of a token are stoichiometric coefficients: 6CO2 → 6CO₂.
 * - "^2+" / "^-" mark charges as superscripts: Fe^3+ → Fe³⁺.
 * Everything else (spaces, arrows, "+") is passed through unchanged.
 */
export const ChemText: React.FC<{ text: string; subScale?: number; style?: React.CSSProperties }> = ({ text, subScale = 0.62, style }) => {
  const parts: React.ReactNode[] = [];
  let i = 0;
  let k = 0;
  const sub: React.CSSProperties = { fontSize: `${subScale}em`, verticalAlign: "-0.28em", lineHeight: 0, letterSpacing: 0 };
  const sup: React.CSSProperties = { fontSize: `${subScale}em`, verticalAlign: "0.62em", lineHeight: 0, letterSpacing: 0 };
  while (i < text.length) {
    const ch = text[i];
    if (ch === "^") {
      let j = i + 1;
      while (j < text.length && /[0-9+\-−]/.test(text[j])) j++;
      parts.push(<span key={k++} style={sup}>{text.slice(i + 1, j).replace("-", "−")}</span>);
      i = j;
      continue;
    }
    if (/[0-9]/.test(ch)) {
      let j = i;
      while (j < text.length && /[0-9]/.test(text[j])) j++;
      const prev = i > 0 ? text[i - 1] : " ";
      const isSub = /[A-Za-z)\]]/.test(prev);
      parts.push(isSub ? <span key={k++} style={sub}>{text.slice(i, j)}</span> : <span key={k++}>{text.slice(i, j)}</span>);
      i = j;
      continue;
    }
    let j = i;
    while (j < text.length && !/[0-9^]/.test(text[j])) j++;
    parts.push(<span key={k++}>{text.slice(i, j)}</span>);
    i = j;
  }
  return <span style={style}>{parts}</span>;
};
