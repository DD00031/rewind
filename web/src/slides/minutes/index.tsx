import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter } from "../../lib/anim";
import { int, longDate } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "minutes",
  title: "Minutes listened",
  requires: ["totals"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 165,
  videoSafe: true,
  caption: (s) => `${int(s.totals!.minutes / 60)} hours of music. That's a lot of listening.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const t = stats.totals!;
    const days = t.minutes / 60 / 24;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 4)}>You listened for</Kicker>
        <Display theme={theme} size={230} style={{ ...enter(frame, 10), color: theme.accent, margin: "24px 0 8px" }}>
          {int(countUp(frame, 12, 50, t.minutes))}
        </Display>
        <Display theme={theme} size={90} style={enter(frame, 18)}>minutes</Display>
        <div style={{ ...enter(frame, 70), fontSize: 50, lineHeight: 1.35, marginTop: 90, color: theme.fg }}>
          That's {days >= 1 ? `${days.toFixed(1)} days` : `${(t.minutes / 60).toFixed(1)} hours`} of music, across {int(t.plays)} plays
          on {t.days_with_music} of {t.days_in_range} days.
        </div>
        {t.top_day && (
          <div style={{ ...enter(frame, 95), fontSize: 44, lineHeight: 1.4, marginTop: 40, color: theme.muted }}>
            Your biggest day was {longDate(t.top_day.date)}: <span style={{ color: theme.accent2 }}>{int(t.top_day.minutes)} minutes</span>.
          </div>
        )}
      </Page>
    );
  },
});
