import type { SlideSpec } from "../remotion/timeline";
import type { CaptionMode } from "../slides/types";
import type { Stats } from "../types/stats";

// Same file layout whether served by `rewind serve` or exported as static files.
export interface Index {
  labels: string[];
  presets: string[];
  default_label: string | null;
  default_preset: string;
}

export interface Preset {
  name: string;
  theme: string;
  slides: SlideSpec[];
  web: { autoplay: boolean; quizzes: boolean };
  video?: { beat_sync?: boolean; music_bed?: boolean };
  narration?: { captions: CaptionMode; voice: boolean };
}

async function json<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json() as Promise<T>;
}

export const loadIndex = () => json<Index>("data/index.json");
export const loadStats = (label: string) => json<Stats>(`data/${encodeURIComponent(label)}/stats.json`);
export const loadPreset = (name: string) => json<Preset>(`data/presets/${encodeURIComponent(name)}.json`);
export const mediaBase = (label: string) => `data/${encodeURIComponent(label)}/`;
