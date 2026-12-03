import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int, titleCase } from "../../lib/format";
import type { Stats } from "../../types/stats";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

const pick = (s: Stats) => {
  const xs = s.seasons!.seasons.filter((x) => x.track);
  return xs.find((x) => x.period === "summer") ?? xs[0];
};

export default defineSlide({
  id: "seasons",
  title: "Your seasons",
  requires: ["seasons"],
  available: (s) => (s.seasons?.seasons.filter((x) => x.track).length ?? 0) >= 2,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 170,
  videoSafe: true,
  caption: (s) => `${titleCase(pick(s).period)} sounded like “${pick(s).track!.track}”.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const seasons = stats.seasons!.seasons.filter((x) => x.track).slice(0, 4);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your seasons</Kicker>
        <Display theme={theme} size={100} style={{ ...enter(frame, 8), marginBottom: 60 }}>A song for every season</Display>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 44 }}>
          {seasons.map((x, i) => (
            <div key={x.period} style={{ ...enter(frame, 22 + i * 12), minWidth: 0 }}>
              <div style={{ fontSize: 36, color: theme.accent2, fontWeight: 600, marginBottom: 16 }}>{titleCase(x.period)}</div>
              <Cover src={x.track!.cover} label={x.track!.album ?? x.track!.track} size={420} theme={theme} radius={18} />
              <div style={{ ...clampText, fontSize: 40, fontWeight: 700, marginTop: 18 }}>{x.track!.track}</div>
              <div style={{ ...clampText, fontSize: 32, color: theme.muted }}>{x.track!.artist} · {int(x.track!.plays)}×</div>
            </div>
          ))}
        </div>
      </Page>
    );
  },
});
