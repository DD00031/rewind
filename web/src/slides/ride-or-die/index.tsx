import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "ride-or-die",
  title: "Ride or die",
  requires: ["time_capsule"],
  available: (s) => (s.time_capsule?.ride_or_die_artists.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(8) }),
  defaultParams: { count: 5 },
  durationInFrames: (_s, p) => 120 + p.count * 12,
  videoSafe: true,
  caption: (s) => `${s.time_capsule!.ride_or_die_artists[0].artist} has been in your top 20 every single year.`,
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const tc = stats.time_capsule!;
    const artists = tc.ride_or_die_artists.slice(0, params.count);
    const tracks = tc.ride_or_die_tracks.slice(0, 3);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Ride or die</Kicker>
        <div style={{ ...enter(frame, 8), fontSize: 48, lineHeight: 1.3, margin: "20px 0 60px" }}>
          In your top 20 every year since {tc.from_year}:
        </div>
        {artists.map((a, i) => (
          <Display key={a.artist} theme={theme} size={i === 0 ? 120 : 84}
            style={{ ...enter(frame, 20 + i * 9), ...clampText, color: i === 0 ? theme.accent : theme.fg, marginBottom: 14 }}>
            {a.artist}
          </Display>
        ))}
        {tracks.length > 0 && (
          <div style={{ ...enter(frame, 30 + artists.length * 9), marginTop: 50, fontSize: 38, color: theme.muted, lineHeight: 1.5 }}>
            And songs that never left: {tracks.map((t) => `“${t.track}” (${int(t.plays)})`).join(", ")}
          </div>
        )}
      </Page>
    );
  },
});
