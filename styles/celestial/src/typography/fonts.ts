/**
 * Font registry for CELESTIAL (all OFL-1.1, via @fontsource). Each family is registered with its
 * latin, latin-ext and vietnamese subsets so Vietnamese diacritics render from the same design.
 * Rendering waits for every face to load (delayRender) — no fallback-font frames.
 */
import { continueRender, delayRender } from "remotion";
import f0 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-300-normal.woff2";
import f1 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-300-normal.woff2";
import f2 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-300-normal.woff2";
import f3 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-400-normal.woff2";
import f4 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-400-normal.woff2";
import f5 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-400-normal.woff2";
import f6 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-500-normal.woff2";
import f7 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-500-normal.woff2";
import f8 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-500-normal.woff2";
import f9 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-600-normal.woff2";
import f10 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-600-normal.woff2";
import f11 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-600-normal.woff2";
import f12 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-vietnamese-700-normal.woff2";
import f13 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-ext-700-normal.woff2";
import f14 from "@fontsource/be-vietnam-pro/files/be-vietnam-pro-latin-700-normal.woff2";
import f15 from "@fontsource/cormorant-garamond/files/cormorant-garamond-vietnamese-500-normal.woff2";
import f16 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-ext-500-normal.woff2";
import f17 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-500-normal.woff2";
import f18 from "@fontsource/cormorant-garamond/files/cormorant-garamond-vietnamese-500-italic.woff2";
import f19 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-ext-500-italic.woff2";
import f20 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-500-italic.woff2";
import f21 from "@fontsource/cormorant-garamond/files/cormorant-garamond-vietnamese-600-normal.woff2";
import f22 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-ext-600-normal.woff2";
import f23 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-600-normal.woff2";
import f24 from "@fontsource/cormorant-garamond/files/cormorant-garamond-vietnamese-600-italic.woff2";
import f25 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-ext-600-italic.woff2";
import f26 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-600-italic.woff2";
import f27 from "@fontsource/cormorant-garamond/files/cormorant-garamond-vietnamese-700-normal.woff2";
import f28 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-ext-700-normal.woff2";
import f29 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-700-normal.woff2";
import f30 from "@fontsource/cormorant-garamond/files/cormorant-garamond-vietnamese-700-italic.woff2";
import f31 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-ext-700-italic.woff2";
import f32 from "@fontsource/cormorant-garamond/files/cormorant-garamond-latin-700-italic.woff2";
import f33 from "@fontsource/fraunces/files/fraunces-vietnamese-600-normal.woff2";
import f34 from "@fontsource/fraunces/files/fraunces-latin-ext-600-normal.woff2";
import f35 from "@fontsource/fraunces/files/fraunces-latin-600-normal.woff2";
import f36 from "@fontsource/playfair-display/files/playfair-display-vietnamese-600-normal.woff2";
import f37 from "@fontsource/playfair-display/files/playfair-display-latin-ext-600-normal.woff2";
import f38 from "@fontsource/playfair-display/files/playfair-display-latin-600-normal.woff2";
import f39 from "@fontsource/lora/files/lora-vietnamese-600-normal.woff2";
import f40 from "@fontsource/lora/files/lora-latin-ext-600-normal.woff2";
import f41 from "@fontsource/lora/files/lora-latin-600-normal.woff2";
import f42 from "@fontsource/literata/files/literata-vietnamese-600-normal.woff2";
import f43 from "@fontsource/literata/files/literata-latin-ext-600-normal.woff2";
import f44 from "@fontsource/literata/files/literata-latin-600-normal.woff2";
// Greek fallback for scientific symbols (β, α, Δ, λ…): Literata's greek subset, registered under its own family
// so it only fills the Greek block behind Be Vietnam Pro / Cormorant Garamond.
import g400 from "@fontsource/literata/files/literata-greek-400-normal.woff2";
import g500 from "@fontsource/literata/files/literata-greek-500-normal.woff2";
import g600 from "@fontsource/literata/files/literata-greek-600-normal.woff2";

const GREEK = "U+0370-0377,U+037A-037F,U+0384-038A,U+038C,U+038E-03A1,U+03A3-03FF";

type Face = { family: string; url: string; weight: string; style: string; unicodeRange: string };

const FACES: Face[] = [
  { family: "Be Vietnam Pro", url: f0, weight: "300", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Be Vietnam Pro", url: f1, weight: "300", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Be Vietnam Pro", url: f2, weight: "300", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Be Vietnam Pro", url: f3, weight: "400", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Be Vietnam Pro", url: f4, weight: "400", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Be Vietnam Pro", url: f5, weight: "400", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Be Vietnam Pro", url: f6, weight: "500", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Be Vietnam Pro", url: f7, weight: "500", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Be Vietnam Pro", url: f8, weight: "500", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Be Vietnam Pro", url: f9, weight: "600", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Be Vietnam Pro", url: f10, weight: "600", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Be Vietnam Pro", url: f11, weight: "600", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Be Vietnam Pro", url: f12, weight: "700", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Be Vietnam Pro", url: f13, weight: "700", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Be Vietnam Pro", url: f14, weight: "700", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Cormorant Garamond", url: f15, weight: "500", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Cormorant Garamond", url: f16, weight: "500", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Cormorant Garamond", url: f17, weight: "500", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Cormorant Garamond", url: f18, weight: "500", style: "italic", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Cormorant Garamond", url: f19, weight: "500", style: "italic", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Cormorant Garamond", url: f20, weight: "500", style: "italic", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Cormorant Garamond", url: f21, weight: "600", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Cormorant Garamond", url: f22, weight: "600", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Cormorant Garamond", url: f23, weight: "600", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Cormorant Garamond", url: f24, weight: "600", style: "italic", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Cormorant Garamond", url: f25, weight: "600", style: "italic", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Cormorant Garamond", url: f26, weight: "600", style: "italic", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Cormorant Garamond", url: f27, weight: "700", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Cormorant Garamond", url: f28, weight: "700", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Cormorant Garamond", url: f29, weight: "700", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Cormorant Garamond", url: f30, weight: "700", style: "italic", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Cormorant Garamond", url: f31, weight: "700", style: "italic", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Cormorant Garamond", url: f32, weight: "700", style: "italic", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Fraunces", url: f33, weight: "600", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Fraunces", url: f34, weight: "600", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Fraunces", url: f35, weight: "600", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Playfair Display", url: f36, weight: "600", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Playfair Display", url: f37, weight: "600", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Playfair Display", url: f38, weight: "600", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Lora", url: f39, weight: "600", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Lora", url: f40, weight: "600", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Lora", url: f41, weight: "600", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Literata", url: f42, weight: "600", style: "normal", unicodeRange: "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB" },
  { family: "Literata", url: f43, weight: "600", style: "normal", unicodeRange: "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF" },
  { family: "Literata", url: f44, weight: "600", style: "normal", unicodeRange: "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD" },
  { family: "Celestial Greek", url: g400, weight: "300 400", style: "normal", unicodeRange: GREEK },
  { family: "Celestial Greek", url: g500, weight: "500", style: "normal", unicodeRange: GREEK },
  { family: "Celestial Greek", url: g600, weight: "600 700", style: "normal", unicodeRange: GREEK },
];

let loaded: Promise<void> | null = null;

export const loadCelestialFonts = () => {
  if (loaded) return loaded;
  if (typeof document === "undefined") return Promise.resolve();
  const handle = delayRender("Loading CELESTIAL fonts");
  loaded = Promise.all(
    FACES.map(async (f) => {
      const face = new FontFace(f.family, `url(${f.url}) format("woff2")`, { weight: f.weight, style: f.style, unicodeRange: f.unicodeRange });
      await face.load();
      document.fonts.add(face);
    }),
  )
    .then(() => continueRender(handle))
    .catch((e) => {
      console.error(e);
      continueRender(handle);
    });
  return loaded;
};

loadCelestialFonts();

export const FONT_DISPLAY = '"Cormorant Garamond", "Celestial Greek", "Be Vietnam Pro", serif';
export const FONT_SANS = '"Be Vietnam Pro", "Celestial Greek", system-ui, sans-serif';
