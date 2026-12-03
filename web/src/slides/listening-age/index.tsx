import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter, progress } from "../../lib/anim";
import { pct } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "listening-age",
  title: "Listening age",
  requires: ["listening_age"],
  available: (s) => (s.listening_age?.coverage ?? 0) >= 0.3,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 170,
  videoSafe: true,
  caption: (s) => {
    const a = s.listening_age!;
    return `Your music sounds like it's from ${Math.round(a.weighted_release_year)}. That makes your listening age ${a.age}.`;
  },
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const a = stats.listening_age!;
    const max = Math.max(...a.decades.map((d) => d.share));
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your listening age</Kicker>
        <Display theme={theme} size={300} style={{ ...enter(frame, 8), color: theme.accent, margin: "10px 0" }}>
          {Math.round(countUp(frame, 10, 45, a.age))}
        </Display>
        <div style={{ ...enter(frame, 50), fontSize: 48, lineHeight: 1.35 }}>
          You listen like someone who turned 18 in {Math.round(a.weighted_release_year)}. Most of your music is from the {a.top_decade}.
        </div>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 18, height: 380, marginTop: 80 }}>
          {a.decades.map((d, i) => (
            <div key={d.decade} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 12, height: "100%", justifyContent: "flex-end" }}>
              <div style={{ fontSize: 30, color: theme.muted, opacity: progress(frame, 80 + i * 5, 12) }}>{pct(d.share)}</div>
              <div style={{ width: "100%", borderRadius: 10, height: `${(d.share / max) * 78 * progress(frame, 70 + i * 5, 28)}%`,
                background: d.decade === a.top_decade ? theme.accent : theme.surface }} />
              <div style={{ fontSize: 32, fontWeight: 600 }}>{d.decade.slice(2)}</div>
            </div>
          ))}
        </div>
      </Page>
    );
  },
});
