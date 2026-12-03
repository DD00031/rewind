import { SLIDES } from "../slides/registry";
import type { ClipRef } from "../slides/types";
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
}

export interface Timeline {
  entries: TimelineEntry[];
  total: number;
  skipped: { id: string; reason: string }[];
}

/** Decide which slides play, in what order, for how long. Same result for the video and the web player. */
export function buildTimeline(stats: Stats, specs: SlideSpec[], mode: "video" | "web", withAudio = true): Timeline {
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
    entries.push({ id: spec.id, from, durationInFrames, params, audio: withAudio && mod.audio ? mod.audio(stats, params) : null });
    from += durationInFrames;
  }
  return { entries, total: from, skipped };
}
