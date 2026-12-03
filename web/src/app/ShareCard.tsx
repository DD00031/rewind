import { Thumbnail } from "@remotion/player";
import { useEffect, useMemo, useRef } from "react";
import { FPS } from "../remotion/Root";
import { HOLD_BEFORE_END, Story, type StoryProps } from "../remotion/Story";
import { buildTimeline, type SlideSpec } from "../remotion/timeline";
import type { Stats } from "../types/stats";

interface Props {
  stats: Stats;
  spec: SlideSpec;
  theme: string;
  base: string;
  onReady: (png: Blob) => void;
  onError: (e: unknown) => void;
}

/**
 * Renders one slide offscreen at full size (1080×1920, no caption, no progress bars) and turns it into a
 * PNG. Mounted only while saving.
 */
export function ShareCard({ stats, spec, theme, base, onReady, onError }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const timeline = useMemo(() => buildTimeline(stats, [spec], "web", { captions: "none", audio: false, musicBed: false }), [stats, spec]);
  const entry = timeline.entries[0];
  const props: StoryProps = useMemo(() => ({
    stats, slides: [spec], theme, mode: "web", audio: false, mediaBase: base, timeline: timeline.entries,
    segments: [], beats: [], captions: "none", targetSeconds: null,
  }), [stats, spec, theme, base, timeline]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { domToBlob } = await import("modern-screenshot");
        await document.fonts.ready;
        const node = box.current!;
        // Let the frame render and its images load.
        for (let i = 0; i < 40; i++) {
          await new Promise((r) => setTimeout(r, 100));
          const imgs = [...node.querySelectorAll("img")];
          if (i > 3 && imgs.every((im) => im.complete)) break;
        }
        const blob = await domToBlob(node, { width: 1080, height: 1920, scale: 1, type: "image/png" });
        if (!cancelled) onReady(blob);
      } catch (e) {
        if (!cancelled) onError(e);
      }
    })();
    return () => { cancelled = true; };
  }, [onReady, onError]);

  if (!entry) return null;
  return (
    <div ref={box} aria-hidden style={{ position: "fixed", left: -20000, top: 0, width: 1080, height: 1920, pointerEvents: "none" }}>
      <Thumbnail component={Story} inputProps={props} compositionWidth={1080} compositionHeight={1920} fps={FPS}
        durationInFrames={entry.durationInFrames} frameToDisplay={entry.durationInFrames - HOLD_BEFORE_END}
        style={{ width: 1080, height: 1920 }} />
    </div>
  );
}

/** Share sheet where the browser has one for files (phones), otherwise a download. */
export async function saveOrShare(png: Blob, name: string, share: boolean): Promise<"shared" | "saved" | "cancelled"> {
  const file = new File([png], name, { type: "image/png" });
  if (share && navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title: "My Rewind" });
      return "shared";
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return "cancelled";
    }
  }
  const url = URL.createObjectURL(png);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  return "saved";
}

export const canShareFiles = () => {
  try {
    return !!navigator.canShare?.({ files: [new File([""], "x.png", { type: "image/png" })] });
  } catch {
    return false;
  }
};

