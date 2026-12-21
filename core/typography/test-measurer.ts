import type { TextMeasurer } from "./types";
import { graphemes } from "./vietnamese";

/** Node tests only: every glyph is 0.5 em wide, i narrower, m wider; no kerning. */
export const testMeasurer: TextMeasurer = {
  width: (text, style) =>
    graphemes(text).reduce((w, g) => w + (/[il.,1]/.test(g) ? 0.25 : /[mMW]/.test(g) ? 0.8 : 0.5) + (style.letterSpacing ?? 0), 0),
  ink: (text) => {
    const nfd = text.normalize("NFD");
    const above = Math.max(0, ...graphemes(text).map((g) => (g.normalize("NFD").match(/[\u0300-\u0309]/g) ?? []).length));
    return { up: 0.72 + 0.2 * above, down: /[gjpqy\u0323]/.test(nfd) ? 0.24 : 0 };
  },
  metrics: () => ({ ascent: 1, descent: 0.25, inkAscent: 1.05, inkDescent: 0.25 }),
};
