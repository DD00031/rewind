import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter } from "../../lib/anim";
import { dateRange, int } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "streaks",
  title: "Streaks",
  requires: ["loyalty"],
  available: (s) => (s.loyalty?.artist_streaks[0]?.days ?? 0) >= 3,
  params: z.object({ count: z.number().int().min(0).max(5) }),
  defaultParams: { count: 4 },
  durationInFrames: () => 160,
  videoSafe: true,
  caption: (s) => {
    const k = s.loyalty!.artist_streaks[0];
    return `${k.days} days in a row with ${k.artist}.`;
  },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const [top, ...rest] = stats.loyalty!.artist_streaks;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your longest streak</Kicker>
        <Display theme={theme} size={260} style={{ ...enter(frame, 8), color: theme.accent, marginTop: 20 }}>
          {int(countUp(frame, 10, 40, top.days))}
        </Display>
        <Display theme={theme} size={80} style={enter(frame, 14)}>days in a row</Display>
        <div style={{ ...enter(frame, 40), fontSize: 56, fontWeight: 700, marginTop: 40, ...clampText }}>with {top.artist}</div>
        <div style={{ ...enter(frame, 46), fontSize: 36, color: theme.muted }}>{dateRange(top.start, top.end)}</div>
        <div style={{ marginTop: 80, display: "flex", flexDirection: "column", gap: 22 }}>
          {rest.slice(0, params.count).map((k, i) => (
            <div key={k.artist} style={{ ...enter(frame, 70 + i * 8), display: "flex", justifyContent: "space-between", gap: 30, fontSize: 40 }}>
              <span style={clampText}>{k.artist}</span><span style={{ color: theme.accent2, flexShrink: 0 }}>{k.days} days</span>
            </div>
          ))}
        </div>
      </Page>
    );
  },
});
