import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import { useEffect, useState } from "react";
import { AbsoluteFill, Audio, continueRender, delayRender, interpolate, Sequence, useCurrentFrame } from "remotion";
import { Beats } from "../lib/beats";
import { MediaBase, useMedia } from "../lib/media";
import { SLIDES } from "../slides/registry";
import { resolveTheme, type Theme } from "../themes";
import { Background } from "../themes/Background";
import type { Stats } from "../types/stats";
import type { CaptionMode } from "../slides/types";
import { Caption, CaptionSpace } from "../slides/ui";
import { buildTimeline, type AudioSegment, type Bed, type SlideSpec, type TimelineEntry } from "./timeline";

export interface StoryProps extends Record<string, unknown> {
  stats: Stats;
  slides: SlideSpec[];
  theme: string;
  mode: "video" | "web";
  audio: boolean;
  mediaBase: string | null; // null in video renders: media comes from the public dir
  captions: CaptionMode;
  targetSeconds: number | null;
  beatSync?: boolean;
  musicBed?: boolean;
  bed?: Bed | null;
  /** Precomputed by calculateMetadata / the web player; built here when missing. */
  timeline?: TimelineEntry[];
  segments?: AudioSegment[];
  beats?: number[];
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

const OVERLAP = 8; // frames a segment rings on under the next one (crossfade)

const SegmentAudio: React.FC<{ seg: AudioSegment; last: boolean }> = ({ seg, last }) => {
  const media = useMedia();
  const src = media(seg.src);
  if (!src) return null;
  const d = seg.durationInFrames + (last ? 0 : OVERLAP);
  const out = last ? 30 : OVERLAP + 4;
  return (
    <Sequence from={seg.from} durationInFrames={d} name={`audio ${seg.src.split("/").pop()}`}>
      <Audio src={src} startFrom={seg.startFrom}
        volume={(f) => interpolate(f, [0, 3, d - out, d], [0, 0.9, 0.9, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
    </Sequence>
  );
};

function useFontsReady() {
  const [handle] = useState(() => delayRender("fonts"));
  useEffect(() => {
    document.fonts.ready.then(() => continueRender(handle));
  }, [handle]);
}

export const Story: React.FC<StoryProps> = (props) => {
  const { stats, slides, theme: themeId, mode, audio, mediaBase, captions, targetSeconds, beatSync, musicBed, bed } = props;
  useFontsReady();
  const theme = resolveTheme(themeId, stats);
  const built = props.timeline && props.segments ? null
    : buildTimeline(stats, slides, mode, { audio, captions, targetSeconds, beatSync, musicBed, bed });
  const entries = props.timeline ?? built!.entries;
  const segments = props.segments ?? built?.segments ?? [];
  const beats = props.beats ?? built?.beats ?? [];
  return (
    <MediaBase.Provider value={mediaBase}>
      <Beats.Provider value={beats}>
        <AbsoluteFill style={{ background: theme.bg }}>
          <Background theme={theme} />
          {entries.map((e) => (
            <Sequence key={`${e.id}-${e.from}`} from={e.from} durationInFrames={e.durationInFrames} name={e.id}>
              <SlideFrame entry={e} stats={stats} theme={theme} />
            </Sequence>
          ))}
          {segments.map((s, i) => <SegmentAudio key={`${s.src}-${s.from}`} seg={s} last={i === segments.length - 1} />)}
        </AbsoluteFill>
      </Beats.Provider>
    </MediaBase.Provider>
  );
};
