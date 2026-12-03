import { SLIDES } from "../slides/registry";
import type { CaptionMode, ClipRef } from "../slides/types";
import type { Stats } from "../types/stats";

export interface SlideSpec {
  id: string;
  params?: Record<string, unknown>;
}

export interface TimelineEntry {
  id: string;
  from: number;
  durationInFrames: number;
  params: Record<string, unknown>;
  audio: ClipRef | null;
  caption: string | null;
}

export interface Timeline {
  entries: TimelineEntry[];
  total: number;
  skipped: { id: string; reason: string }[];
}

/** Decide which slides play, in what order, for how long. Same result for the video and the web player. */
export interface TimelineOptions {
  audio?: boolean;
  captions?: CaptionMode;
  /** Preset video.target_length: durations are scaled to fit (within 0.6x-1.6x so animations still read). */
  targetSeconds?: number | null;
  fps?: number;
}

export function buildTimeline(stats: Stats, specs: SlideSpec[], mode: "video" | "web", opts: TimelineOptions = {}): Timeline {
  const { audio: withAudio = true, captions = "template", targetSeconds = null, fps = 30 } = opts;
  const entries: TimelineEntry[] = [];
  const skipped: Timeline["skipped"] = [];
  let from = 0;
  for (const spec of specs) {
    const mod = SLIDES[spec.id];
    if (!mod) {
      skipped.push({ id: spec.id, reason: "no such slide in this version" });
      continue;
    }
    if (mode === "video" && !mod.videoSafe) {
      skipped.push({ id: spec.id, reason: "web only" });
      continue;
    }
    const missing = mod.requires.filter((k) => stats[k] == null);
    if (missing.length) {
      skipped.push({ id: spec.id, reason: `missing ${missing.join(", ")}${stats.skipped?.[missing[0]] ? ` (${stats.skipped[missing[0]]})` : ""}` });
      continue;
    }
    const parsed = mod.params.safeParse({ ...mod.defaultParams, ...(spec.params ?? {}) });
    if (!parsed.success) {
      skipped.push({ id: spec.id, reason: `invalid params: ${parsed.error.issues.map((i) => i.message).join("; ")}` });
      continue;
    }
    const params = parsed.data as Record<string, unknown>;
    if (mod.available && !mod.available(stats, params)) {
      skipped.push({ id: spec.id, reason: "not enough data" });
      continue;
    }
    const durationInFrames = Math.max(30, Math.round(mod.durationInFrames(stats, params)));
    entries.push({
      id: spec.id, from, durationInFrames, params,
      audio: withAudio && mod.audio ? mod.audio(stats, params) : null,
      // "llm" captions arrive with milestone 7; until then they fall back to the templates.
      caption: captions !== "none" && mod.caption ? mod.caption(stats, params) : null,
    });
    from += durationInFrames;
  }
  if (targetSeconds && from > 0) {
    const k = Math.min(1.6, Math.max(0.6, (targetSeconds * fps) / from));
    let at = 0;
    for (const e of entries) {
      e.from = at;
      e.durationInFrames = Math.max(30, Math.round(e.durationInFrames * k));
      at += e.durationInFrames;
    }
    from = at;
  }
  return { entries, total: from, skipped };
}
