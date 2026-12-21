/**
 * Deterministic font loading. Text is measured and painted only after every face of a FontSet has
 * loaded; a face that fails to load stops the render instead of silently using a system font.
 */
import React, { createContext, useContext, useEffect, useState } from "react";
import { cancelRender, continueRender, delayRender } from "remotion";

export interface FontFaceSpec {
  family: string;
  /** Bundled asset URL (import x from "@fontsource/…/file.woff2"). */
  url: string;
  /** "400", or a range such as "100 900". */
  weight: string;
  style?: "normal" | "italic";
  unicodeRange?: string;
}
export interface FontSet {
  id: string;
  faces: FontFaceSpec[];
}

/** Subset ranges used by @fontsource for Latin fonts with Vietnamese support. */
export const UNICODE_RANGES = {
  latin:
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
  latinExt:
    "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF",
  vietnamese: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB",
  greek: "U+0370-0377,U+037A-037F,U+0384-038A,U+038C,U+038E-03A1,U+03A3-03FF",
} as const;

const loading = new Map<string, Promise<void>>();
const ready = new Set<string>();

/** Loads a font set once per page. */
export function loadFontSet(set: FontSet): Promise<void> {
  const running = loading.get(set.id);
  if (running) return running;
  const promise = Promise.all(
    set.faces.map(async (f) => {
      const face = new FontFace(f.family, `url(${f.url})`, { weight: f.weight, style: f.style ?? "normal", unicodeRange: f.unicodeRange });
      try {
        document.fonts.add(await face.load());
      } catch (e) {
        throw new Error(`Font "${f.family}" ${f.weight} ${f.style ?? "normal"} (set "${set.id}") failed to load from ${f.url}: ${String(e)}`);
      }
    }),
  ).then(() => void ready.add(set.id));
  loading.set(set.id, promise);
  return promise;
}

const FontContext = createContext(false);

/**
 * Renders its children once the font sets are loaded and holds the frame until then. Wrap a
 * composition's root (including <QaLayoutProbe>) in it; text components require one.
 */
export const FontGate: React.FC<{ fonts: FontSet[]; children: React.ReactNode }> = ({ fonts, children }) => {
  const key = fonts.map((f) => f.id).join("|");
  const [loadedKey, setLoadedKey] = useState(() => (fonts.every((f) => ready.has(f.id)) ? key : null));
  useEffect(() => {
    if (fonts.every((f) => ready.has(f.id))) {
      setLoadedKey(key);
      return;
    }
    const handle = delayRender(`Loading fonts: ${key}`);
    Promise.all(fonts.map(loadFontSet))
      .then(() => {
        setLoadedKey(key);
        continueRender(handle);
      })
      .catch((e) => cancelRender(e));
    // `key` identifies the sets; the array itself is often a new literal on every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  if (loadedKey !== key) return null;
  return <FontContext.Provider value>{children}</FontContext.Provider>;
};

/** Throws a helpful error when text would be measured before its fonts exist. */
export const useFontsReady = (component: string): void => {
  if (!useContext(FontContext)) throw new Error(`<${component}> must be rendered inside <FontGate fonts={[…]}>, so text is measured with its real font.`);
};
