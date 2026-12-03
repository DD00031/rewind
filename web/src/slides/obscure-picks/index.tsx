import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Kicker, Page, Rows } from "../ui";

export default defineSlide({
  id: "obscure-picks",
  title: "Obscure picks",
  requires: ["obscure_picks"],
  available: (s) => (s.obscure_picks?.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(6) }),
  defaultParams: { count: 4 },
  durationInFrames: (_s, p) => 120 + p.count * 14,
  videoSafe: true,
  caption: (s) => {
    const o = s.obscure_picks![0];
    const who = o.listeners === 1 ? "one person" : `${int(o.listeners)} people`;
    return `Only ${who} on ListenBrainz played “${o.track.track}”. You played it ${int(o.track.plays)} times.`;
  },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const picks = stats.obscure_picks!.slice(0, params.count);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Deep cuts</Kicker>
        <Display theme={theme} size={96} style={{ ...enter(frame, 8), marginBottom: 60 }}>Before anyone else</Display>
        <Rows theme={theme} enter={enter} start={22} ranks={false} items={picks.map((o) => ({
          title: o.track.track, subtitle: o.track.artist, cover: o.track.cover, coverLabel: o.track.album ?? o.track.track,
          meta: `${int(o.listeners)} listener${o.listeners === 1 ? "" : "s"} on ListenBrainz · you: ${int(o.track.plays)}`,
        }))} />
      </Page>
    );
  },
});
