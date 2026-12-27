// Pastel "highlighter" tones. Each source and each document gets one, so colors link answers to their evidence.
export const TONES = [
  { bg: "#e9e0ff", mark: "#d6c6ff", fg: "#5a3fb0" }, // lilac
  { bg: "#d8f3e4", mark: "#b8ebd0", fg: "#1d7550" }, // mint
  { bg: "#ffe5d6", mark: "#ffd0b4", fg: "#a8531f" }, // peach
  { bg: "#dcedff", mark: "#bfdfff", fg: "#23609b" }, // sky
  { bg: "#fff3c4", mark: "#ffe68c", fg: "#7d6100" }, // butter
  { bg: "#ffe0ea", mark: "#ffc6d9", fg: "#9e2f58" }, // rose
];
export const sourceTone = (id) => TONES[(id - 1 + TONES.length) % TONES.length];
export const docTone = (i) => TONES[i % TONES.length];
