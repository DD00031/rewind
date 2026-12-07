import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { clock, weekdayDate } from "../../lib/format";
import { defineSlide } from "../types";
import { ArtBackdrop, Cover, Display, fitSize, Kicker, Lede, Page, phase, pop } from "../ui";

const REVEAL = 62; // the date first, then the song

export default defineSlide({
  id: "intro-track",
  title: "First song of the year",
  requires: ["firsts"],
  available: (s) => !!s.firsts?.first_listen,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 200,
  minDurationInFrames: () => REVEAL + 50,
  videoSafe: true,
  audio: (s) => (s.firsts?.first_listen?.track.clip ? { src: s.firsts.first_listen.track.clip } : null),
  caption: (s) => {
    const f = s.firsts!.first_listen!;
    return `It started with “${f.track.track}” at ${clock(f.at)} on ${weekdayDate(f.at)}.`;
  },
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const f = stats.firsts!.first_listen!;
    return (
      <>
        <ArtBackdrop src={f.track.cover} theme={theme} opacity={phase(frame, REVEAL - 6, Infinity, 20)} />
        <Page theme={theme} style={{ opacity: phase(frame, 0, REVEAL, 10) }}>
          <Lede theme={theme} style={enter(frame, 4)}>Let's start at the very beginning</Lede>
          <Display theme={theme} size={130} style={{ ...enter(frame, 12, 18, 40), color: theme.accent, marginTop: 40, lineHeight: 1.05 }}>
            {weekdayDate(f.at).replace(/^\w+ /, "")}
          </Display>
          <Display theme={theme} size={130} style={{ ...enter(frame, 20, 18, 40), lineHeight: 1.05 }}>{clock(f.at)}</Display>
        </Page>
        {frame >= REVEAL - 2 && (
          <Page theme={theme}>
            <Cover src={f.track.cover} label={f.track.album ?? f.track.track} size={640} theme={theme} radius={18} shadow style={pop(frame, REVEAL, 22, 0.8)} />
            <Kicker theme={theme} style={{ ...enter(frame, REVEAL + 14), marginTop: 70 }}>The first song you played in {stats.meta.year ?? stats.meta.label}</Kicker>
            <Display theme={theme} size={Math.max(64, fitSize(f.track.track, 110))} style={{ ...enter(frame, REVEAL + 20), marginTop: 24 }}>{f.track.track}</Display>
            <Lede theme={theme} style={{ ...enter(frame, REVEAL + 28), marginTop: 18, color: theme.muted }}>{f.track.artist}</Lede>
          </Page>
        )}
      </>
    );
  },
});
