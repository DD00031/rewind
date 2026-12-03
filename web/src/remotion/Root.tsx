import { Composition } from "remotion";
import { SAMPLE_STATS } from "./sample";
import { Story, type StoryProps } from "./Story";
import { buildTimeline } from "./timeline";

export const FPS = 30;
export const MINIMAL = ["intro", "minutes", "top-tracks", "top-artists", "top-albums", "top-genres", "discoveries", "summary-card"];

export const Root: React.FC = () => (
  <Composition
    id="Rewind"
    component={Story}
    width={1080}
    height={1920}
    fps={FPS}
    durationInFrames={FPS * 10}
    defaultProps={{
      stats: SAMPLE_STATS, slides: MINIMAL.map((id) => ({ id })), theme: "mono", mode: "video", audio: true, mediaBase: null,
      captions: "template", targetSeconds: null, beatSync: true, musicBed: true, bed: null, voice: false,
    } satisfies StoryProps}
    calculateMetadata={({ props }) => {
      const t = buildTimeline(props.stats, props.slides, props.mode,
        { audio: props.audio, captions: props.captions, targetSeconds: props.targetSeconds, fps: FPS,
          beatSync: props.beatSync, musicBed: props.musicBed, bed: props.bed, voice: props.voice });
      return {
        durationInFrames: Math.max(1, t.total),
        props: { ...props, timeline: t.entries, segments: t.segments, beats: t.beats, skipped: t.skipped },
      };
    }}
  />
);
