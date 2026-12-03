import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import { useEffect, useState } from "react";
import { AbsoluteFill, Audio, continueRender, delayRender, interpolate, Sequence, useCurrentFrame } from "remotion";
import { MediaBase, useMedia } from "../lib/media";
import { SLIDES } from "../slides/registry";
import { resolveTheme, type Theme } from "../themes";
import { Background } from "../themes/Background";
import type { Stats } from "../types/stats";
import type { CaptionMode } from "../slides/types";
import { Caption, CaptionSpace } from "../slides/ui";
import { buildTimeline, type SlideSpec, type TimelineEntry } from "./timeline";

export interface StoryProps extends Record<string, unknown> {
  stats: Stats;
  slides: SlideSpec[];
  theme: string;
  mode: "video" | "web";
  audio: boolean;
  mediaBase: string | null; // null in video renders: media comes from the public dir
  captions: CaptionMode;
  targetSeconds: number | null;
  timeline?: TimelineEntry[];
}

const FADE = 10;

const SlideFrame: React.FC<{ entry: TimelineEntry; stats: Stats; theme: Theme }> = ({ entry, stats, theme }) => {
  const frame = useCurrentFrame();
  const mod = SLIDES[entry.id];
  const d = entry.durationInFrames;
  const opacity = interpolate(frame, [0, FADE, d - FADE, d], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity }}>
      <CaptionSpace.Provider value={!!entry.caption}>
        <mod.Component stats={stats} params={entry.params} theme={theme} durationInFrames={d} />
      </CaptionSpace.Provider>
      {entry.caption && <Caption theme={theme} text={entry.caption} />}
    </AbsoluteFill>
  );
};

const SlideAudio: React.FC<{ entry: TimelineEntry }> = ({ entry }) => {
  const media = useMedia();
  const src = media(entry.audio?.src);
  if (!src) return null;
  const d = entry.durationInFrames;
  return (
    <Audio src={src} startFrom={entry.audio?.startFrom ?? 0}
      volume={(f) => interpolate(f, [0, 15, d - 20, d], [0, 0.9, 0.9, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
  );
};

function useFontsReady() {
  const [handle] = useState(() => delayRender("fonts"));
  useEffect(() => {
    document.fonts.ready.then(() => continueRender(handle));
  }, [handle]);
}

export const Story: React.FC<StoryProps> = ({ stats, slides, theme: themeId, mode, audio, mediaBase, captions, targetSeconds, timeline }) => {
  useFontsReady();
  const theme = resolveTheme(themeId, stats);
  const entries = timeline ?? buildTimeline(stats, slides, mode, { audio, captions, targetSeconds }).entries;
  return (
    <MediaBase.Provider value={mediaBase}>
      <AbsoluteFill style={{ background: theme.bg }}>
        <Background theme={theme} />
        {entries.map((e) => (
          <Sequence key={`${e.id}-${e.from}`} from={e.from} durationInFrames={e.durationInFrames} name={e.id}>
            <SlideFrame entry={e} stats={stats} theme={theme} />
            {audio && e.audio && <SlideAudio entry={e} />}
          </Sequence>
        ))}
      </AbsoluteFill>
    </MediaBase.Provider>
  );
};
