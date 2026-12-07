import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter, progress } from "../../lib/anim";
import { pct } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Em, Kicker, Lede, Page, pop, Teaser } from "../ui";

const REVEAL = 58;

export default defineSlide({
  id: "listening-age",
  title: "Listening age",
  requires: ["listening_age"],
  available: (s) => (s.listening_age?.coverage ?? 0) >= 0.3,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 220,
  minDurationInFrames: () => REVEAL + 100,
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
      <>
        <Teaser theme={theme} title="New year, new listening age?" sub="Let's find out." b={REVEAL} />
        {frame >= REVEAL - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, REVEAL + 2)}>Your listening age</Kicker>
            <Display theme={theme} size={420} style={{ ...pop(frame, REVEAL + 6, 18, 0.6), color: theme.accent, margin: "10px 0 0", lineHeight: 0.95 }}>
              {Math.round(countUp(frame, REVEAL + 6, 40, a.age))}
            </Display>
            <Lede theme={theme} style={{ ...enter(frame, REVEAL + 46), marginTop: 40 }}>
              You listen like someone who turned 18 in <Em theme={theme}>{Math.round(a.weighted_release_year)}</Em>.
              Most of your music is from the <Em theme={theme}>{a.top_decade}</Em>.
            </Lede>
            <div style={{ display: "flex", alignItems: "flex-end", gap: 18, height: 300, width: "100%", marginTop: 80 }}>
              {a.decades.map((d, i) => (
                <div key={d.decade} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 12, height: "100%", justifyContent: "flex-end" }}>
                  <div style={{ fontSize: 30, color: theme.muted, opacity: progress(frame, REVEAL + 80 + i * 5, 12) }}>{pct(d.share)}</div>
                  <div style={{ width: "100%", borderRadius: 12, height: `${(d.share / max) * 74 * progress(frame, REVEAL + 66 + i * 5, 28)}%`,
                    background: d.decade === a.top_decade ? theme.accent : `${theme.fg}26` }} />
                  <div style={{ fontSize: 32, fontWeight: 700 }}>{d.decade.slice(2)}</div>
                </div>
              ))}
            </div>
          </Page>
        )}
      </>
    );
  },
});
