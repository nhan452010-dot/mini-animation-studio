/**
 * Vietnamese and Unicode text helpers. Pure functions, no DOM.
 */

const TONES = ["", "\u0300", "\u0301", "\u0309", "\u0303", "\u0323"];
const VOWELS = ["a", "ă", "â", "e", "ê", "i", "o", "ô", "ơ", "u", "ư", "y"];

/** All 72 vowel + tone combinations and đ, in both cases (146 letters). */
export const VIETNAMESE_LETTERS: readonly string[] = (() => {
  const lower = [...VOWELS.flatMap((v) => TONES.map((t) => (v + t).normalize("NFC"))), "đ"];
  return [...lower, ...lower.map((c) => c.toUpperCase())];
})();

/** Letters with the tallest and lowest ink; used to measure how much vertical room a line needs. */
export const VIETNAMESE_EXTREMES = "ẤẦẨẪẮẰẲẴẾỀỂỄỐỒỔỖỚỜỞỠỨỪỬỮĨŨỶỸẬẶỆỘỢỰỴgjpqyậặệộợựỵ";

/**
 * Canonical form used everywhere. Text pasted from macOS or some editors arrives decomposed
 * (letter + combining marks); fonts position those marks badly or not at all.
 */
export const normalizeText = (text: string): string => text.normalize("NFC").replace(/\r\n?/g, "\n");

const segmenter = new Intl.Segmenter("vi", { granularity: "grapheme" });
/** User-perceived characters. */
export const graphemes = (text: string): string[] => Array.from(segmenter.segment(text), (s) => s.segment);
export const graphemeCount = (text: string): number => graphemes(text).length;

export const upperVi = (text: string): string => text.toLocaleUpperCase("vi");

/** "Trường Đại học" → "Truong Dai hoc"; for ids, file names and search. */
export const stripDiacritics = (text: string): string =>
  text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D");

/** Function words that read badly at the end of a line or cue because they belong to what follows. */
const LEADING_WORDS = new Set(
  ("và hoặc hay nhưng mà là của các những một mỗi mọi trong ngoài trên dưới với để cho từ đến tới về bởi do vì nên " +
    "khi nếu thì tại ở như không chưa đã đang sẽ được bị rất cũng vẫn còn chỉ có theo qua hơn cái con chiếc loài những sự việc cuộc nền khoảng").split(" "),
);

const bare = (word: string): string => word.toLocaleLowerCase("vi").replace(/^[\s"'“‘(\[]+|[\s"'”’)\].,;:!?…]+$/g, "");

/** True when `word` should stay on the same line as the next word. */
export const bindsToNext = (word: string): boolean => !/[.,;:!?…)\]]$/.test(word) && LEADING_WORDS.has(bare(word));

const UNIT_RE =
  /^(?:[munpkMGTh]?(?:m|g|s|l|L|mol|Hz|W|J|V|A|Pa|eV|B|K|N)[²³23]?|cm[²³23]?|mm[²³23]?|km\/h|m\/s[²2]?|°C|°F|%|‰|₫|đồng|triệu|tỷ|tỉ|nghìn|ngàn|tấn|mét|lít|năm|ngày|giờ|phút|giây|tuổi|lần|độ)[.,;:!?…)]*$/;
/** True for "300 km", "2,5 triệu", "triệu km": a number, its magnitude and its unit stay together. */
export const isNumberWithUnit = (word: string, next: string): boolean => /(?:\d|^nghìn|^ngàn|^triệu|^tỷ|^tỉ)$/.test(word) && UNIT_RE.test(next);

export type PauseKind = "sentence" | "clause" | "none";
/** Pause implied by the punctuation that ends `word`. */
export const pauseAfter = (word: string): PauseKind => {
  const w = word.replace(/["'”’)\]]+$/, "");
  if (/[.!?…]$/.test(w)) return "sentence";
  if (/[,;:–—]$/.test(w)) return "clause";
  return "none";
};
