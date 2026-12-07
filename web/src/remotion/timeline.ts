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
  /** Never trimmed below this (the slide's last part must still land). */
  minFrames: number;
  /** Narration for this slide (from `rewind ai`), starting VOICE_LEAD frames in. */
  voice: { src: string; durationInFrames: number } | null;
}

/** Frames between a slide starting and its narration starting. */
export const VOICE_LEAD = 12;

/** One stretch of continuous music: a clip played from `startFrom` (frames into the clip). */
export interface AudioSegment {
  src: string;
  from: number;
  durationInFrames: number;
  startFrom: number;
}

/** The generated share-safe loop (see py/rewind/media/bed.py). */
export interface Bed {
  src: string;
  bpm: number;
  beats: number[];
  duration: number;
}

export interface Timeline {
  entries: TimelineEntry[];
  total: number;
  skipped: { id: string; reason: string }[];
  segments: AudioSegment[];
  /** Absolute frames of the beats that play, for beat-driven visuals. */
  beats: number[];
}

/** Decide which slides play, in what order, for how long. Same result for the video and the web player. */
export interface TimelineOptions {
  audio?: boolean;
  captions?: CaptionMode;
  /** Preset video.target_length: durations are scaled to fit (within 0.6x-1.6x so animations still read). */
  targetSeconds?: number | null;
  fps?: number;
  /** Snap slide changes to beats of the music playing under them. */
  beatSync?: boolean;
  /** Slides without their own clip keep music going with other top-track clips. */
  musicBed?: boolean;
  /** Share-safe: no clips, this generated loop instead. */
  bed?: Bed | null;
  /** Play the narration `rewind ai` made (preset narration.voice). */
  voice?: boolean;
}

export function buildTimeline(stats: Stats, specs: SlideSpec[], mode: "video" | "web", opts: TimelineOptions = {}): Timeline {
  const { audio: withAudio = true, captions = "template", targetSeconds = null, fps = 30, beatSync = false, musicBed = true, bed = null, voice = false } = opts;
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
    const template = captions !== "none" && mod.caption ? mod.caption(stats, params) : null;
    // LLM captions (from `rewind ai`) replace the template where there is one for this slide.
    const caption = captions === "llm" && template ? stats.ai?.captions?.[spec.id] ?? template : template;
    // Narration only when it says what's on screen (or captions are off).
    const v = voice ? stats.ai?.voice?.[spec.id] : undefined;
    const narration = v && (captions === "none" || v.text === caption) ? { src: v.src, durationInFrames: Math.ceil(v.duration * fps) } : null;
    let durationInFrames = Math.max(30, Math.round(mod.durationInFrames(stats, params)));
    if (narration) durationInFrames = Math.max(durationInFrames, VOICE_LEAD + narration.durationInFrames + 24);
    const minFrames = Math.min(durationInFrames, Math.round(mod.minDurationInFrames?.(stats, params) ?? 0));
    entries.push({
      id: spec.id, from, durationInFrames, params, minFrames,
      audio: withAudio && mod.audio ? mod.audio(stats, params) ?? null : null,
      caption, voice: narration,
    });
    from += durationInFrames;
  }
  if (targetSeconds && from > 0) {
    const k = Math.min(1.6, Math.max(0.6, (targetSeconds * fps) / from));
    let at = 0;
    for (const e of entries) {
      e.from = at;
      const min = Math.max(e.minFrames, e.voice ? VOICE_LEAD + e.voice.durationInFrames + 24 : 30);
      e.durationInFrames = Math.max(min, Math.round(e.durationInFrames * k));
      at += e.durationInFrames;
    }
  }
  const { segments, beats, total } = scoreMusic(stats, entries, { withAudio, beatSync, musicBed, bed, fps });
  return { entries, total, skipped, segments, beats };
}

interface Source { src: string; beats: number[] | null; duration: number; lead: number }

const FADE_OUT = 2; // clips fade out over their last 2 s (see media/clips.py)

/**
 * Lay music under the slides and, with beat sync, move each slide change onto a beat of the music
 * playing at that moment (preferring the start of a bar near the slide's natural length).
 */
function scoreMusic(stats: Stats, entries: TimelineEntry[],
  o: { withAudio: boolean; beatSync: boolean; musicBed: boolean; bed: Bed | null; fps: number }) {
  const { fps } = o;
  const clips = stats.clips ?? {};
  const source = (src: string): Source => {
    const info = clips[src];
    // Real clips have a 1 s fade-in baked in, so start after it.
    return { src, beats: info?.beats?.length ? info.beats : null, duration: info?.duration ?? 30, lead: 1 };
  };
  let pool: Source[] = [];
  if (o.withAudio && o.musicBed) {
    const own = new Set(entries.map((e) => e.audio?.src).filter(Boolean));
    const ranked = [...new Set([...(stats.tops?.tracks ?? []).map((t) => t.clip), ...Object.keys(clips)].filter((c): c is string => !!c))];
    pool = ranked.filter((c) => !own.has(c)).map(source);
    if (!pool.length) pool = ranked.map(source);
  } else if (!o.withAudio && o.bed) {
    pool = [{ src: o.bed.src, beats: o.bed.beats, duration: o.bed.duration, lead: 0 }];
  }
  let next = 0;
  const segments: AudioSegment[] = [];
  const beats: number[] = [];
  type Seg = { s: Source; from: number; clipStart: number; firstBeat: number };
  let seg: Seg | null = null;
  const close = (end: number) => {
    if (!seg || end <= seg.from) return;
    segments.push({ src: seg.s.src, from: seg.from, durationInFrames: end - seg.from, startFrom: Math.round(seg.clipStart * fps) });
    for (const b of seg.s.beats ?? []) {
      const f = seg.from + Math.round((b - seg.clipStart) * fps);
      if (b >= seg.clipStart && f < end) beats.push(f);
    }
  };
  const open = (s: Source, at: number): Seg => {
    let clipStart = s.lead;
    let firstBeat = 0;
    if (o.beatSync && s.beats) {
      firstBeat = Math.max(0, s.beats.findIndex((b) => b >= s.lead - 0.05));
      clipStart = s.beats[firstBeat] ?? s.lead;
    }
    return { s, from: at, clipStart, firstBeat };
  };

  let t = 0;
  for (const e of entries) {
    const want = e.durationInFrames;
    const pos = () => seg!.clipStart + (t - seg!.from) / fps; // seconds into the current clip
    const fits = () => !!seg && pos() + want / fps + 0.5 <= seg.s.duration - (seg.s.lead ? FADE_OUT : 0);
    if (e.audio?.src && o.withAudio && seg?.s.src === e.audio.src && fits()) {
      // the clip this slide wants is already playing: keep it going
    } else if (e.audio?.src && o.withAudio) {
      close(t);
      seg = open(source(e.audio.src), t);
    } else if (pool.length && !fits()) {
      close(t);
      seg = open(pool[next++ % pool.length], t);
    } else if (!pool.length && !(e.audio?.src && o.withAudio)) {
      close(t);
      seg = null;
    }
    let d = want;
    if (seg && o.beatSync && seg.s.beats) {
      const p = pos();
      const target = p + want / fps;
      const limit = seg.s.duration - (seg.s.lead ? FADE_OUT : 0) - 0.2;
      const bs = seg.s.beats;
      // never shorter than the narration, otherwise at most 40% shorter than planned
      const floor = Math.max(e.minFrames / fps,
        e.voice ? (VOICE_LEAD + e.voice.durationInFrames + 12) / fps : Math.max(1, (0.6 * want) / fps));
      let best = -1;
      let bestCost = Infinity;
      for (let i = 0; i < bs.length; i++) {
        const b = bs[i];
        if (b <= p + floor || b > limit) continue;
        const ratio = (b - p) / (want / fps);
        const onBar = (i - seg.firstBeat) % 4 === 0;
        // distance to the natural length, with bar starts favoured when they're close enough
        const cost = Math.abs(b - target) + (onBar && ratio >= 0.75 && ratio <= 1.35 ? 0 : 1.5);
        if (cost < bestCost) { bestCost = cost; best = i; }
      }
      if (best >= 0) {
        // Round against the segment start so frame rounding never accumulates within a segment.
        const end = seg.from + Math.round((bs[best] - seg.clipStart) * fps);
        if (end - t >= 30) d = end - t;
      }
    }
    e.from = t;
    e.durationInFrames = d;
    t += d;
  }
  close(t);
  return { segments, beats, total: t };
}
