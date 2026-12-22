import React from "react";

/** A sine wave as an SVG path. `length` is the wavelength in px, `phase` in turns; `ramp` px of the start fade in from zero. */
export const wavePath = (x0: number, x1: number, y: number, length: number, amplitude: number, phase: number, ramp = 160): string => {
  const step = 6;
  let d = "";
  for (let x = x0; x <= x1; x += step) {
    const a = amplitude * Math.min(1, (x - x0) / ramp);
    d += `${d ? "L" : "M"}${x} ${(y + a * Math.sin(2 * Math.PI * ((x - x0) / length - phase))).toFixed(1)}`;
  }
  return d;
};

export const LightWave: React.FC<{ x0: number; x1: number; y: number; length: number; amplitude: number; phase: number; color: string; width?: number }> = ({
  x0, x1, y, length, amplitude, phase, color, width = 9,
}) => (x1 - x0 < 6 ? null : <path d={wavePath(x0, x1, y, length, amplitude, phase)} fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" />);
