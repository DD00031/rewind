import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter } from "../../lib/anim";
import { int, pct } from "../../lib/format";
import { defineSlide } from "../types";
import { Cover, Display, Em, fitSize, Kicker, Lede, Page, pop } from "../ui";

export default defineSlide({
  id: "discoveries",
  title: "New discoveries",
  requires: ["discovery"],
  available: (s) => !!s.discovery?.reliable && s.discovery.new_artists > 0,
  params: z.object({ count: z.number().int().min(0).max(5) }),
  defaultParams: { count: 3 },
  durationInFrames: () => 180,
  videoSafe: true,
  audio: (s) => {
    const name = s.discovery?.biggest?.artist;
    const clip = s.tops?.tracks.find((t) => t.artist === name && t.clip)?.clip;
    return clip ? { src: clip } : null;
  },
  caption: (s) => `${int(s.discovery!.new_artists)} artists were new to you this year.`,
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const d = stats.discovery!;
    const rest = d.top_new.slice(1, 1 + params.count);
    return (
      <Page theme={theme}>
        <Kicker theme={theme} style={enter(frame, 2)}>New this year</Kicker>
        <Display theme={theme} size={fitSize(int(d.new_artists), 260, 900, 0.74)} style={{ ...pop(frame, 8, 18, 0.6), color: theme.accent, marginTop: 20 }}>
          {int(countUp(frame, 8, 40, d.new_artists))}
        </Display>
        <Display theme={theme} size={90} style={enter(frame, 16)}>new artists</Display>
        <Lede theme={theme} style={{ ...enter(frame, 40), marginTop: 30, color: theme.muted }}>
          They got <Em theme={theme}>{pct(d.new_artist_share_of_plays)}</Em> of your listening.
        </Lede>
        {d.biggest && (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", marginTop: 90 }}>
            <Cover src={d.biggest.image ?? d.biggest.cover} label={d.biggest.artist} size={300} theme={theme} radius={150} shadow style={pop(frame, 62, 18, 0.7)} />
            <Kicker theme={theme} style={{ ...enter(frame, 72), fontSize: 38, marginTop: 34 }}>Biggest discovery</Kicker>
            <Display theme={theme} size={fitSize(d.biggest.artist, 80)} style={{ ...enter(frame, 76), marginTop: 12 }}>{d.biggest.artist}</Display>
            <div style={{ ...enter(frame, 82), fontSize: 38, color: theme.muted, marginTop: 12 }}>{int(d.biggest.plays)} plays</div>
          </div>
        )}
        {rest.length > 0 && (
          <Lede theme={theme} style={{ ...enter(frame, 100), fontSize: 38, color: theme.muted, marginTop: 56 }}>
            Also new: {rest.map((a) => a.artist).join(", ")}
          </Lede>
        )}
      </Page>
    );
  },
});
