import { useCallback, useEffect, useMemo, useRef } from "react";
import { FPS } from "../remotion/Root";
import type { Timeline } from "../remotion/timeline";
import type { Stats } from "../types/stats";

const LEVEL = 0.9;
const DUCK = 0.28; // under narration, as in the video
const XFADE_MS = 600;

interface Track { el: HTMLAudioElement; src: string; target: number }

/**
 * Music for the tap-through web story. The video bakes music into the timeline; here a slide can be
 * on screen for as long as the viewer likes, so the music lives outside the Remotion player:
 * each slide asks for the clip the timeline planned under it, a clip that's already playing simply
 * carries on, and when a clip runs out the next top-track clip takes over.
 */
export function useStoryMusic(stats: Stats, timeline: Timeline, base: string, enabled: boolean) {
  const current = useRef<Track | null>(null);
  const duck = useRef(1);
  const paused = useRef(false);
  const fades = useRef(new Set<number>());

  // Clip and position (seconds) planned under the start of each slide.
  const plan = useMemo(() => timeline.entries.map((e) => {
    const seg = timeline.segments.find((s) => e.from >= s.from && e.from < s.from + s.durationInFrames);
    return seg ? { src: seg.src, at: seg.startFrom / FPS + (e.from - seg.from) / FPS } : null;
  }), [timeline]);
  // What plays next when a clip ends: the timeline's own order first, then the other top tracks.
  const pool = useMemo(() => [...new Set([
    ...timeline.segments.map((s) => s.src),
    ...(stats.tops?.tracks ?? []).map((t) => t.clip).filter((c): c is string => !!c),
  ])], [timeline, stats]);

  const ramp = (el: HTMLAudioElement, to: number, ms: number, done?: () => void) => {
    const from = el.volume;
    const t0 = performance.now();
    const id = window.setInterval(() => {
      const k = Math.min(1, (performance.now() - t0) / ms);
      el.volume = Math.max(0, Math.min(1, from + (to - from) * k));
      if (k >= 1) { window.clearInterval(id); fades.current.delete(id); done?.(); }
    }, 30);
    fades.current.add(id);
  };

  const start = useCallback((src: string, at: number) => {
    const old = current.current;
    if (old) ramp(old.el, 0, XFADE_MS, () => { old.el.pause(); old.el.src = ""; });
    const el = new Audio(base + src);
    el.preload = "auto";
    el.volume = 0;
    const track: Track = { el, src, target: LEVEL };
    current.current = track;
    el.addEventListener("loadedmetadata", () => { el.currentTime = Math.min(at, Math.max(0, el.duration - 3)); }, { once: true });
    el.addEventListener("ended", () => {
      if (current.current !== track) return;
      const i = pool.indexOf(src);
      const next = pool[(i + 1) % pool.length] ?? src;
      start(next, 1); // clips have a 1 s fade-in baked in
    });
    if (!paused.current) el.play().catch(() => undefined);
    ramp(el, LEVEL * duck.current, XFADE_MS);
  }, [base, pool]);

  /** The viewer arrived on slide i. */
  const enter = useCallback((i: number) => {
    if (!enabled) return;
    const want = plan[i];
    const cur = current.current;
    if (!want) {
      if (!cur && pool.length) start(pool[0], 1);
      return; // no plan for this slide: whatever plays keeps playing
    }
    if (cur && cur.src === want.src) return; // same clip: let it carry on
    start(want.src, want.at);
  }, [enabled, plan, pool, start]);

  const setDuck = useCallback((on: boolean) => {
    const k = on ? DUCK : 1;
    if (duck.current === k) return;
    duck.current = k;
    const cur = current.current;
    if (cur) ramp(cur.el, LEVEL * k, on ? 150 : 400);
  }, []);

  const pause = useCallback(() => { paused.current = true; current.current?.el.pause(); }, []);
  const resume = useCallback(() => { paused.current = false; current.current?.el.play().catch(() => undefined); }, []);
  const stop = useCallback(() => {
    const cur = current.current;
    current.current = null;
    if (cur) ramp(cur.el, 0, XFADE_MS, () => { cur.el.pause(); cur.el.src = ""; });
  }, []);

  useEffect(() => () => {
    for (const id of fades.current) window.clearInterval(id);
    const cur = current.current;
    if (cur) { cur.el.pause(); cur.el.src = ""; }
  }, []);

  return { enter, pause, resume, stop, setDuck };
}
