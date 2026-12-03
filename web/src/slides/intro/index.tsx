import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "intro",
  title: "Year title",
  requires: ["totals"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 120,
  videoSafe: true,
  caption: (s) => `This was your ${s.meta.year ?? s.meta.label} in music.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const year = String(stats.meta.year ?? stats.meta.label);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 6)}>Your year in music</Kicker>
        <div style={{ display: "flex", marginTop: 20 }}>
          {year.split("").map((ch, i) => (
            <Display key={i} theme={theme} size={year.length > 4 ? 150 : 330} style={{ ...enter(frame, 14 + i * 4, 18, 140), color: i % 2 ? theme.accent : theme.fg }}>
              {ch}
            </Display>
          ))}
        </div>
        <Display theme={theme} size={110} style={{ ...enter(frame, 40), marginTop: 30 }}>Rewind</Display>
      </Page>
    );
  },
});
