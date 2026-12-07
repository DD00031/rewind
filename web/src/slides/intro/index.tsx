import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, Kicker, Lede, Page, pop } from "../ui";

export default defineSlide({
  id: "intro",
  title: "Year title",
  requires: ["totals"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 130,
  videoSafe: true,
  caption: (s) => `This was your ${s.meta.year ?? s.meta.label} in music.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const year = String(stats.meta.year ?? stats.meta.label);
    const long = year.length > 4;
    return (
      <Page theme={theme}>
        <Kicker theme={theme} style={enter(frame, 4)}>Your year in music</Kicker>
        <div style={{ display: "flex", justifyContent: "center", marginTop: 24 }}>
          {year.split("").map((ch, i) => (
            <Display key={i} theme={theme} size={long ? 150 : 300} style={{ ...pop(frame, 10 + i * 5, 20, 0.4), color: i % 2 ? theme.accent : theme.fg }}>
              {ch}
            </Display>
          ))}
        </div>
        <Display theme={theme} size={130} style={{ ...enter(frame, 36, 18, 50), marginTop: 10 }}>Rewind</Display>
        <Lede theme={theme} style={{ ...enter(frame, 62, 16, 30), marginTop: 70, color: theme.muted }}>
          Let's see what you've been listening to.
        </Lede>
      </Page>
    );
  },
});
