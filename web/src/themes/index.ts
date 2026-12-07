import type { Stats } from "../types/stats";

export interface Theme {
  id: string;
  bg: string;
  surface: string;
  fg: string;
  muted: string;
  accent: string;
  accent2: string;
  fontBody: string;
  fontDisplay: string;
  contours: boolean;
  contourStrength: number; // line opacity multiplier
  /** Colour worlds for the moving background, one per slide in turn (hex, 2-4 colours each). */
  scenes: string[][];
  /** How strongly the background glows (0 = flat bg). */
  glow: number;
  /** Film grain opacity. */
  grain: number;
  /** Light backgrounds: blobs are painted with multiply-like softness instead of light. */
  light?: boolean;
}

const fonts = {
  fontBody: "'Inter Variable', system-ui, sans-serif",
  // Archivo at its widest and heaviest: the big, confident display type of a year-in-review.
  fontDisplay: "'Archivo Variable', 'Inter Variable', system-ui, sans-serif",
};

export const THEMES: Record<string, Theme> = {
  mono: {
    id: "mono", bg: "#0b0b0c", surface: "#18181b", fg: "#f4f1ea", muted: "#a19c94",
    accent: "#f4f1ea", accent2: "#ff5a36", contours: false, contourStrength: 1, ...fonts,
    scenes: [["#ff5a36", "#3a3a40"], ["#5a5a63", "#ff5a36"], ["#2e2e33", "#8f8b84"], ["#ff5a36", "#1d1d21", "#6b6b73"]],
    glow: 0.45, grain: 0.07,
  },
  "topo-dark": {
    id: "topo-dark", bg: "#0c1418", surface: "#13232a", fg: "#e8f1ee", muted: "#8fb0aa",
    accent: "#7ef0c4", accent2: "#f2b84b", contours: true, contourStrength: 0.7, ...fonts,
    scenes: [["#1f8a70", "#f2b84b"], ["#165a72", "#7ef0c4"], ["#7a4b1c", "#1f8a70"], ["#2a6f97", "#f2b84b", "#7ef0c4"]],
    glow: 0.7, grain: 0.06,
  },
  paper: {
    id: "paper", bg: "#f2ede3", surface: "#e4dccd", fg: "#1d1b18", muted: "#6e675c",
    accent: "#c8442a", accent2: "#2b6a8f", contours: true, contourStrength: 1.2, ...fonts,
    scenes: [["#f0b49a", "#a9c7d8"], ["#e9d18f", "#f0b49a"], ["#a9c7d8", "#cfe0c3"], ["#f0b49a", "#e9d18f", "#a9c7d8"]],
    glow: 0.8, grain: 0.05, light: true,
  },
  aurora: {
    id: "aurora", bg: "#121016", surface: "#221d2b", fg: "#f6f3ff", muted: "#b9b0cc",
    accent: "#b4f05a", accent2: "#a58bff", contours: false, contourStrength: 1, ...fonts,
    scenes: [
      ["#7b5cff", "#b4f05a", "#3dd6f5"],
      ["#ff4f8b", "#ffb547", "#7b5cff"],
      ["#22d39b", "#3d7bff", "#b4f05a"],
      ["#ff6a3d", "#ff4f8b", "#3d7bff"],
      ["#a58bff", "#3dd6f5", "#ff4f8b"],
    ],
    glow: 1, grain: 0.08,
  },
};

/** Every theme a preset can name; "palette" is built from the year's covers. */
export const THEME_IDS = [...Object.keys(THEMES), "palette"];

// --- colour helpers --------------------------------------------------------------
function hexToHsl(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  const r = ((n >> 16) & 255) / 255, g = ((n >> 8) & 255) / 255, b = (n & 255) / 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
  if (max === min) return [0, 0, l];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  const h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, s, l];
}

export function hslToHex(h: number, s: number, l: number): string {
  h = ((h % 360) + 360) % 360;
  const a = s * Math.min(l, 1 - l);
  const f = (n: number) => {
    const k = (n + h / 30) % 12;
    const c = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(Math.max(0, Math.min(1, c)) * 255).toString(16).padStart(2, "0");
  };
  return `#${f(0)}${f(8)}${f(4)}`;
}

/** Mix two hex colours (t = 0 → a, 1 → b). */
export function mix(a: string, b: string, t: number): string {
  const pa = parseInt(a.slice(1), 16), pb = parseInt(b.slice(1), 16);
  const ch = (s: number) => Math.round(((pa >> s) & 255) * (1 - t) + ((pb >> s) & 255) * t);
  return `#${((ch(16) << 16) | (ch(8) << 8) | ch(0)).toString(16).padStart(6, "0")}`;
}

/** Theme built from the year's top album covers. */
function paletteTheme(stats: Stats): Theme {
  const p = stats.palette?.length ? stats.palette : ["#3a2a5e", "#e9724c"];
  const hs = p.map(hexToHsl);
  const vivid = [...hs].sort((a, b) => b[1] * (1 - Math.abs(b[2] - 0.55)) - a[1] * (1 - Math.abs(a[2] - 0.55)));
  const [h0, s0] = hs[0];
  const [ha, sa] = vivid[0];
  const [hb, sb] = vivid[1] ?? vivid[0];
  const hb2 = hb + (Math.abs(hb - ha) < 25 ? 150 : 0); // two clearly different hues
  // Saturated, mid-light versions of the cover colours, rotated a little per scene for variety.
  const glowOf = (h: number, s: number) => hslToHex(h, Math.max(0.6, Math.min(0.95, s + 0.25)), 0.55);
  // Each slide gets its own pair of colours: the covers' two main hues, then turned around the wheel.
  const scenes = [0, 55, -45, 110, -100, 160].map((rot, i) => i % 2
    ? [glowOf(hb2 + rot, sb), glowOf(ha + rot, sa), glowOf(ha + rot + 180, 0.6)]
    : [glowOf(ha + rot, sa), glowOf(hb2 + rot, sb), glowOf(hb2 + rot + 180, 0.6)]);
  return {
    id: "palette",
    bg: hslToHex(h0, Math.min(0.4, s0), 0.07),
    surface: hslToHex(h0, Math.min(0.45, s0), 0.15),
    fg: hslToHex(h0, 0.25, 0.96),
    muted: hslToHex(h0, 0.18, 0.74),
    accent: hslToHex(ha, Math.max(0.65, sa), 0.7),
    accent2: hslToHex(hb2, Math.max(0.55, sb), 0.68),
    contours: false,
    contourStrength: 1,
    scenes,
    glow: 0.9,
    grain: 0.08,
    ...fonts,
  };
}

export function resolveTheme(id: string, stats: Stats): Theme {
  if (id === "palette") return paletteTheme(stats);
  return THEMES[id] ?? THEMES.mono;
}
