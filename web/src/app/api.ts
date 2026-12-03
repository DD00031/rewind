import type { SlideSpec } from "../remotion/timeline";
import type { CaptionMode } from "../slides/types";
import type { Stats } from "../types/stats";

// Same file layout whether served by `rewind serve` or exported as static files.
export interface Index {
  labels: string[];
  presets: string[];
  default_label: string | null;
  default_preset: string;
  /** `rewind serve` opened on this machine: the editor may save presets. False in static exports. */
  editable?: boolean;
  user_presets?: string[];
}

export interface Preset {
  name: string;
  theme: string;
  slides: SlideSpec[];
  web: { autoplay: boolean; quizzes: boolean; advance?: "tap" | "auto" };
  video?: { target_length?: string | null; fps?: number; beat_sync?: boolean; music_bed?: boolean; share_safe?: boolean };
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

async function send<T>(method: string, url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, { method, headers: { "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) {
    const detail = await r.json().then((j) => j.detail).catch(() => r.statusText);
    throw new Error(String(detail));
  }
  return r.json() as Promise<T>;
}

export const savePreset = (name: string, p: Preset) => send<Preset>("PUT", `api/presets/${encodeURIComponent(name)}`, p);
export const deletePreset = (name: string) => send<{ deleted: string; still_known: boolean }>("DELETE", `api/presets/${encodeURIComponent(name)}`);

/** The preset as a YAML file for ~/.config/rewind/presets (JSON values are valid YAML flow style). */
export function presetYaml(name: string, p: Preset): string {
  const j = (v: unknown) => JSON.stringify(v);
  const block = (key: string, obj: Record<string, unknown> | undefined) =>
    obj ? [`${key}:`, ...Object.entries(obj).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => `  ${k}: ${j(v)}`)] : [];
  const params = p.slides.filter((s) => Object.keys(s.params ?? {}).length);
  return [
    "# Rewind preset. Save as ~/.config/rewind/presets/" + name + ".yaml",
    `name: ${j(name)}`,
    `theme: ${j(p.theme)}`,
    "slides:",
    `  order: ${j(p.slides.map((s) => s.id))}`,
    ...(params.length ? ["  params:", ...params.map((s) => `    ${s.id}: ${j(s.params)}`)] : []),
    ...block("narration", p.narration),
    ...block("video", p.video),
    ...block("web", p.web),
    "",
  ].join("\n");
}
