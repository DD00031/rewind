import "@fontsource-variable/archivo/wdth.css";
import "@fontsource-variable/inter";
import { useEffect, useState } from "react";
import { AbsoluteFill, Audio, continueRender, delayRender, Easing, interpolate, Sequence, useCurrentFrame } from "remotion";
import { Beats } from "../lib/beats";
import { MediaBase, useMedia } from "../lib/media";
import { SLIDES } from "../slides/registry";
import { resolveTheme, type Theme } from "../themes";
import { Background, SceneStarts } from "../themes/Background";
import type { Stats } from "../types/stats";
import type { CaptionMode } from "../slides/types";
import { Caption, CaptionSpace } from "../slides/ui";
import { buildTimeline, VOICE_LEAD, type AudioSegment, type Bed, type SlideSpec, type TimelineEntry } from "./timeline";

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
  /** Play narration from `rewind ai` (preset narration.voice). */
  voice?: boolean;
  /** Precomputed by calculateMetadata / the web player; built here when missing. */
  timeline?: TimelineEntry[];
  segments?: AudioSegment[];
  beats?: number[];
}


const FADE = 10;
const IN = 14; // frames a slide takes to arrive
/** The web player holds each slide this many frames before its end: the last frame before it fades out. */
export const HOLD_BEFORE_END = FADE + 1;

const SlideFrame: React.FC<{ entry: TimelineEntry; stats: Stats; theme: Theme }> = ({ entry, stats, theme }) => {
  const frame = useCurrentFrame();
  const mod = SLIDES[entry.id];
  const d = entry.durationInFrames;
  const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
  // Arrive: fade in from slightly large and soft. Leave: fade out while settling back and blurring.
  const tin = interpolate(frame, [0, IN], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.8, 0.2, 1) });
  const tout = interpolate(frame, [d - FADE, d], [0, 1], { ...clamp, easing: Easing.bezier(0.5, 0, 0.8, 0.4) });
  const opacity = Math.min(tin, 1 - tout);
  const scale = 1 + 0.05 * (1 - tin) - 0.04 * tout;
  const blur = 10 * (1 - tin) + 8 * tout;
  return (
    <AbsoluteFill style={{ opacity, transform: `scale(${scale})`, filter: blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : undefined }}>
      <CaptionSpace.Provider value={!!entry.caption}>
        <mod.Component stats={stats} params={entry.params} theme={theme} durationInFrames={d} />
      </CaptionSpace.Provider>
      {entry.caption && <Caption theme={theme} text={entry.caption} />}
    </AbsoluteFill>
  );
};

const OVERLAP = 8; // frames a segment rings on under the next one (crossfade)

const DUCK = 0.28; // music level under narration
const DUCK_RAMP = 8;

/** 1 normally, DUCK while someone is talking, with short ramps. */
function duckAt(frame: number, talk: [number, number][]): number {
  let k = 1;
  for (const [a, b] of talk) {
    const v = interpolate(frame, [a - DUCK_RAMP, a, b, b + DUCK_RAMP * 2], [1, DUCK, DUCK, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    k = Math.min(k, v);
  }
  return k;
}

const SegmentAudio: React.FC<{ seg: AudioSegment; last: boolean; talk: [number, number][] }> = ({ seg, last, talk }) => {
  const media = useMedia();
  const src = media(seg.src);
  if (!src) return null;
  const d = seg.durationInFrames + (last ? 0 : OVERLAP);
  const out = last ? 30 : OVERLAP + 4;
  return (
    <Sequence from={seg.from} durationInFrames={d} name={`audio ${seg.src.split("/").pop()}`}>
      <Audio src={src} startFrom={seg.startFrom}
        volume={(f) => interpolate(f, [0, 3, d - out, d], [0, 0.9, 0.9, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
          * duckAt(seg.from + f, talk)} />
    </Sequence>
  );
};

const VoiceAudio: React.FC<{ entry: TimelineEntry }> = ({ entry }) => {
  const media = useMedia();
  const src = media(entry.voice?.src);
  if (!src || !entry.voice) return null;
  return (
    <Sequence from={entry.from + VOICE_LEAD} durationInFrames={entry.voice.durationInFrames} name={`voice ${entry.id}`}>
      <Audio src={src} volume={1} />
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
  const { stats, slides, theme: themeId, mode, audio, mediaBase, captions, targetSeconds, beatSync, musicBed, bed, voice } = props;
  useFontsReady();
  const theme = resolveTheme(themeId, stats);
  const built = props.timeline && props.segments ? null
    : buildTimeline(stats, slides, mode, { audio, captions, targetSeconds, beatSync, musicBed, bed, voice });
  const entries = props.timeline ?? built!.entries;
  const segments = props.segments ?? built?.segments ?? [];
  const beats = props.beats ?? built?.beats ?? [];
  const talk: [number, number][] = entries.filter((e) => e.voice)
    .map((e) => [e.from + VOICE_LEAD, e.from + VOICE_LEAD + e.voice!.durationInFrames]);
  return (
    <MediaBase.Provider value={mediaBase}>
      <Beats.Provider value={beats}>
        <AbsoluteFill style={{ background: theme.bg }}>
          <SceneStarts.Provider value={entries.map((e) => e.from)}>
            <Background theme={theme} />
          </SceneStarts.Provider>
          {entries.map((e) => (
            <Sequence key={`${e.id}-${e.from}`} from={e.from} durationInFrames={e.durationInFrames} name={e.id}>
              <SlideFrame entry={e} stats={stats} theme={theme} />
            </Sequence>
          ))}
          {segments.map((s, i) => <SegmentAudio key={`${s.src}-${s.from}`} seg={s} last={i === segments.length - 1} talk={talk} />)}
          {entries.filter((e) => e.voice).map((e) => <VoiceAudio key={`voice-${e.id}-${e.from}`} entry={e} />)}
        </AbsoluteFill>
      </Beats.Provider>
    </MediaBase.Provider>
  );
};
