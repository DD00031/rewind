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
}

const fonts = {
  fontBody: "'Inter Variable', system-ui, sans-serif",
  fontDisplay: "'Space Grotesk Variable', 'Inter Variable', system-ui, sans-serif",
};

export const THEMES: Record<string, Theme> = {
  mono: {
    id: "mono", bg: "#0b0b0c", surface: "#18181b", fg: "#f4f1ea", muted: "#8f8b84",
    accent: "#f4f1ea", accent2: "#ff5a36", contours: false, contourStrength: 1, ...fonts,
  },
  "topo-dark": {
    id: "topo-dark", bg: "#0c1418", surface: "#13232a", fg: "#e8f1ee", muted: "#7f9a96",
    accent: "#7ef0c4", accent2: "#f2b84b", contours: true, contourStrength: 1, ...fonts,
  },
  paper: {
    id: "paper", bg: "#f2ede3", surface: "#e4dccd", fg: "#1d1b18", muted: "#6e675c",
    accent: "#c8442a", accent2: "#2b6a8f", contours: true, contourStrength: 1.5, ...fonts,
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

const hsl = (h: number, s: number, l: number) => `hsl(${h.toFixed(0)} ${(s * 100).toFixed(0)}% ${(l * 100).toFixed(0)}%)`;

/** Theme built from the year's top album covers. */
function paletteTheme(stats: Stats): Theme {
  const p = stats.palette?.length ? stats.palette : ["#3a2a5e", "#e9724c"];
  const hs = p.map(hexToHsl);
  const vivid = [...hs].sort((a, b) => b[1] * (1 - Math.abs(b[2] - 0.55)) - a[1] * (1 - Math.abs(a[2] - 0.55)));
  const [h0, s0] = hs[0];
  const [ha, sa] = vivid[0];
  const [hb, sb] = vivid[1] ?? vivid[0];
  return {
    id: "palette",
    bg: hsl(h0, Math.min(0.5, s0), 0.09),
    surface: hsl(h0, Math.min(0.45, s0), 0.15),
    fg: hsl(h0, 0.25, 0.95),
    muted: hsl(h0, 0.15, 0.68),
    accent: hsl(ha, Math.max(0.55, sa), 0.66),
    accent2: hsl(hb + (hb === ha ? 160 : 0), Math.max(0.5, sb), 0.6),
    contours: true,
    contourStrength: 1,
    ...fonts,
  };
}

export function resolveTheme(id: string, stats: Stats): Theme {
  if (id === "palette") return paletteTheme(stats);
  return THEMES[id] ?? THEMES.mono;
}
