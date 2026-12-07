import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { countUp, enter } from "../../lib/anim";
import { int, longDate } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Em, fitSize, Kicker, Lede, Page, pop, Teaser } from "../ui";

const REVEAL = 66;

export default defineSlide({
  id: "minutes",
  title: "Minutes listened",
  requires: ["totals"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 220,
  minDurationInFrames: () => REVEAL + 100,
  videoSafe: true,
  caption: (s) => `${int(s.totals!.minutes / 60)} hours of music. That's a lot of listening.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const t = stats.totals!;
    const days = t.minutes / 60 / 24;
    return (
      <>
        <Teaser theme={theme} title="You listened to a lot this year." sub="We kept a tally." b={REVEAL} />
        {frame >= REVEAL - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, REVEAL + 2)}>{days >= 3 ? "Bravo" : "Nice"}</Kicker>
            <Display theme={theme} size={fitSize(int(t.minutes), 280, 900, 0.74)} style={{ ...pop(frame, REVEAL + 6, 16, 0.7), color: theme.accent, margin: "30px 0 10px" }}>
              {int(countUp(frame, REVEAL + 6, 55, t.minutes))}
            </Display>
            <Display theme={theme} size={86} style={enter(frame, REVEAL + 14)}>minutes listened</Display>
            <Lede theme={theme} style={{ ...enter(frame, REVEAL + 66), marginTop: 90 }}>
              That's <Em theme={theme}>{days >= 1 ? `${days.toFixed(1)} days` : `${(t.minutes / 60).toFixed(1)} hours`}</Em> of music,
              across {int(t.plays)} plays on {t.days_with_music} of {t.days_in_range} days.
            </Lede>
            {t.top_day && (
              <Lede theme={theme} style={{ ...enter(frame, REVEAL + 84), marginTop: 36, color: theme.muted, fontSize: 40 }}>
                Your biggest day was {longDate(t.top_day.date)}: <Em theme={theme}>{int(t.top_day.minutes)} minutes</Em>.
              </Lede>
            )}
          </Page>
        )}
      </>
    );
  },
});
