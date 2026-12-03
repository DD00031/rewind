import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter } from "../../lib/anim";
import { int, pct } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "discoveries",
  title: "New discoveries",
  requires: ["discovery"],
  available: (s) => !!s.discovery?.reliable && s.discovery.new_artists > 0,
  params: z.object({ count: z.number().int().min(0).max(5) }),
  defaultParams: { count: 3 },
  durationInFrames: () => 165,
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
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>New this year</Kicker>
        <Display theme={theme} size={240} style={{ ...enter(frame, 8), color: theme.accent, marginTop: 20 }}>
          {int(countUp(frame, 10, 40, d.new_artists))}
        </Display>
        <Display theme={theme} size={84} style={enter(frame, 14)}>new artists</Display>
        <div style={{ ...enter(frame, 40), fontSize: 46, color: theme.muted, marginTop: 30 }}>
          They got {pct(d.new_artist_share_of_plays)} of your listening.
        </div>
        {d.biggest && (
          <div style={{ ...enter(frame, 62), display: "flex", alignItems: "center", gap: 40, marginTop: 90 }}>
            <Cover src={d.biggest.image ?? d.biggest.cover} label={d.biggest.artist} size={260} theme={theme} radius={130} />
            <div style={{ minWidth: 0 }}>
              <Kicker theme={theme} style={{ fontSize: 36 }}>Biggest discovery</Kicker>
              <div style={{ ...clampText, fontSize: 66, fontWeight: 700, marginTop: 8 }}>{d.biggest.artist}</div>
              <div style={{ fontSize: 38, color: theme.accent2, marginTop: 6 }}>{int(d.biggest.plays)} plays</div>
            </div>
          </div>
        )}
        {rest.length > 0 && (
          <div style={{ ...enter(frame, 85), fontSize: 40, color: theme.muted, marginTop: 60, lineHeight: 1.5 }}>
            Also new: {rest.map((a) => a.artist).join(", ")}
          </div>
        )}
      </Page>
    );
  },
});
