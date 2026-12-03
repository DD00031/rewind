import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { clock, weekdayDate } from "../../lib/format";
import { defineSlide } from "../types";
import { Cover, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "intro-track",
  title: "First song of the year",
  requires: ["firsts"],
  available: (s) => !!s.firsts?.first_listen,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 150,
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
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>The first song you played in {stats.meta.year ?? stats.meta.label}</Kicker>
        <Cover src={f.track.cover} label={f.track.album ?? f.track.track} size={600} theme={theme} radius={20}
          style={{ ...enter(frame, 10, 22, 120), margin: "50px 0" }} />
        <Display theme={theme} size={f.track.track.length > 18 ? 84 : 112} style={enter(frame, 22)}>{f.track.track}</Display>
        <div style={{ ...enter(frame, 30), fontSize: 50, color: theme.muted, marginTop: 16 }}>{f.track.artist}</div>
        <div style={{ ...enter(frame, 44), fontSize: 44, color: theme.accent2, marginTop: 40 }}>
          {weekdayDate(f.at)}, {clock(f.at)}
        </div>
      </Page>
    );
  },
});
