import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { dateRange } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Display, Kicker, Page, seriesColors } from "../ui";

const days = (a: string, b: string) => (Date.parse(b) - Date.parse(a)) / 86400000 + 1;

export default defineSlide({
  id: "eras",
  title: "Your eras",
  requires: ["eras"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: (s) => 130 + (s.eras?.length ?? 0) * 16,
  videoSafe: true,
  caption: (s) => `Your year came in ${s.eras!.length} chapters.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const eras = stats.eras!;
    const colors = seriesColors(theme, stats.palette);
    const total = eras.reduce((n, e) => n + days(e.start, e.end), 0);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your eras</Kicker>
        <Display theme={theme} size={104} style={{ ...enter(frame, 8), marginBottom: 50 }}>{eras.length} chapters</Display>
        <div style={{ display: "flex", height: 40, borderRadius: 20, overflow: "hidden", marginBottom: 60,
          clipPath: `inset(0 ${(1 - progress(frame, 18, 40)) * 100}% 0 0)` }}>
          {eras.map((e, i) => <div key={i} style={{ width: `${(days(e.start, e.end) / total) * 100}%`, background: colors[i % colors.length] }} />)}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 40 }}>
          {eras.map((e, i) => (
            <div key={i} style={{ ...enter(frame, 30 + i * 12), display: "flex", gap: 30 }}>
              <div style={{ width: 14, borderRadius: 7, background: colors[i % colors.length], flexShrink: 0 }} />
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 30, color: theme.muted }}>{dateRange(e.start, e.end)}</div>
                <div style={{ ...clampText, fontSize: 52, fontWeight: 700 }}>{e.name}</div>
                <div style={{ ...clampText, fontSize: 34, color: theme.muted }}>{e.artists.join(", ")}</div>
              </div>
            </div>
          ))}
        </div>
      </Page>
    );
  },
});
