import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const LONG_DAYS = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"];
const CHRONO = {
  night_owl: ["Night owl", "You came alive after dark."],
  early_bird: ["Early bird", "You started the day with music."],
  daytime: ["Daytime listener", "Music got you through the day."],
  evening: ["Evening listener", "Your music came out in the evening."],
} as const;
const hour = (h: number) => `${String(h).padStart(2, "0")}:00`;

export default defineSlide({
  id: "clock-heatmap",
  title: "When you listened",
  requires: ["habits"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 170,
  videoSafe: true,
  caption: (s) => `${CHRONO[s.habits!.chronotype][1]} Peak hour: ${hour(s.habits!.peak_hour)}.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const h = stats.habits!;
    const max = Math.max(...h.heatmap.flat(), 1);
    const reveal = progress(frame, 22, 50) * 24;
    const cell = 34;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>When you listened</Kicker>
        <Display theme={theme} size={110} style={{ ...enter(frame, 8), color: theme.accent, marginBottom: 60 }}>
          {CHRONO[h.chronotype][0]}
        </Display>
        <div style={{ display: "grid", gridTemplateColumns: `70px repeat(24, ${cell}px)`, gap: 4, fontSize: 22, color: theme.muted }}>
          {h.heatmap.map((row, d) => [
            <div key={`l${d}`} style={{ alignSelf: "center" }}>{DAYS[d]}</div>,
            ...row.map((v, hr) => (
              <div key={`${d}-${hr}`} style={{
                height: cell * 1.7, borderRadius: 6, background: theme.accent,
                opacity: hr < reveal ? 0.08 + 0.92 * Math.sqrt(v / max) : 0,
                outline: d === h.peak_weekday && hr === h.peak_hour ? `3px solid ${theme.fg}` : undefined,
              }} />
            )),
          ])}
          <div />
          {Array.from({ length: 24 }, (_, i) => <div key={`h${i}`} style={{ textAlign: "center" }}>{i % 6 === 0 ? i : ""}</div>)}
        </div>
        <div style={{ ...enter(frame, 80), fontSize: 48, lineHeight: 1.4, marginTop: 70 }}>
          Most of all on <span style={{ color: theme.accent2 }}>{LONG_DAYS[h.peak_weekday]}</span> around{" "}
          <span style={{ color: theme.accent2 }}>{hour(h.peak_hour)}</span>.
        </div>
      </Page>
    );
  },
});
