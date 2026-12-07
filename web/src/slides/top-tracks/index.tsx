import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int } from "../../lib/format";
import type { TrackRef } from "../../types/stats";
import { defineSlide } from "../types";
import { ArtBackdrop, Cover, Display, Em, fitSize, Kicker, Lede, Page, phase, pop, Rows, Teaser } from "../ui";
import type { Theme } from "../../themes";

const TEASE = 60;
const STEP = 50; // frames per song in the countdown
const HERO = 90; // the #1 song
const LIST = 130; // the recap

interface P { count: number; with_audio: boolean; countdown: boolean }

/** How many songs get their own moment before #1 (#5..#2). */
const steps = (n: number, p: P) => (p.countdown ? Math.max(0, Math.min(n, p.count, 5) - 1) : 0);
const plan = (n: number, p: P) => {
  const hero = (p.countdown ? TEASE : 0) + steps(n, p) * STEP;
  return { hero, list: hero + HERO, end: hero + HERO + LIST };
};

const Spotlight: React.FC<{ t: TrackRef; rank: number; at: number; until: number; theme: Theme; top?: boolean }> = ({ t, rank, at, until, theme, top }) => {
  const frame = useCurrentFrame();
  const o = phase(frame, at, until, 10);
  if (o <= 0) return null;
  return (
    <>
      <ArtBackdrop src={t.cover} theme={theme} opacity={o} />
      <Page theme={theme} style={{ opacity: o }}>
        <Cover src={t.cover} label={t.album ?? t.track} size={top ? 680 : 600} theme={theme} radius={14} shadow style={pop(frame, at, 20, 0.82)} />
        <Kicker theme={theme} style={{ ...enter(frame, at + 8), marginTop: 64, fontSize: top ? 46 : 64 }}>
          {top ? "Your top song" : `#${rank}`}
        </Kicker>
        <Display theme={theme} size={Math.max(64, fitSize(t.track, 104))} style={{ ...enter(frame, at + 12), marginTop: 20 }}>{t.track}</Display>
        <Lede theme={theme} style={{ ...enter(frame, at + 18), marginTop: 16, color: theme.muted }}>{t.artist}</Lede>
        <Lede theme={theme} style={{ ...enter(frame, at + 26), marginTop: 30, fontSize: 40 }}>
          {top ? <>You played it <Em theme={theme}>{int(t.plays)} times</Em>. {int(t.minutes)} minutes of it.</>
            : <>{int(t.plays)} plays</>}
        </Lede>
      </Page>
    </>
  );
};

export default defineSlide<P>({
  id: "top-tracks",
  title: "Top songs",
  requires: ["tops"],
  available: (s) => (s.tops?.tracks.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(10), with_audio: z.boolean(), countdown: z.boolean() }),
  defaultParams: { count: 5, with_audio: true, countdown: true },
  durationInFrames: (s, p) => plan(s.tops?.tracks.length ?? 0, p).end + (p.count > 5 ? 20 : 0),
  minDurationInFrames: (s, p) => plan(s.tops?.tracks.length ?? 0, p).list + 70,
  videoSafe: true,
  audio: (s, p) => {
    const clip = p.with_audio ? s.tops?.tracks[0]?.clip : null;
    return clip ? { src: clip } : null;
  },
  caption: (s) => { const t = s.tops!.tracks[0]; return `“${t.track}” by ${t.artist} was the one you came back to most: ${int(t.plays)} times.`; },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const tracks = stats.tops!.tracks.slice(0, params.count);
    const k = steps(tracks.length, params);
    const { hero, list } = plan(tracks.length, params);
    const n = stats.totals?.unique_tracks;
    return (
      <>
        {params.countdown && (
          <Teaser theme={theme} b={TEASE}
            title={n ? <><span style={{ color: theme.accent }}>{int(n)}</span> songs kept you company</> : "Some songs kept you company"}
            sub="But one rose above them all. Cue the countdown." />
        )}
        {Array.from({ length: k }, (_, j) => {
          const rank = k + 1 - j; // #5 first
          const at = TEASE + j * STEP;
          return <Spotlight key={rank} t={tracks[rank - 1]} rank={rank} at={at} until={at + STEP + 10} theme={theme} />;
        })}
        <Spotlight t={tracks[0]} rank={1} at={hero} until={list + 10} theme={theme} top />
        {frame >= list - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, list + 2)}>Your top songs</Kicker>
            <div style={{ width: "100%", marginTop: 56 }}>
              <Rows theme={theme} start={list + 8} size={tracks.length > 6 ? 110 : 160} enter={(f, s) => enter(f, s, 14, 50)}
                items={tracks.map((t) => ({ title: t.track, subtitle: t.artist, meta: `${int(t.plays)} plays`, cover: t.cover, coverLabel: t.album ?? t.track }))} />
            </div>
          </Page>
        )}
      </>
    );
  },
});
