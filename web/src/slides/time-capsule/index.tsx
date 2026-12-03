import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int, titleCase } from "../../lib/format";
import type { PeriodTop, Stats } from "../../types/stats";
import { defineSlide } from "../types";
import { Display, Kicker, Page, Rows } from "../ui";

const P = z.object({ granularity: z.enum(["season", "year", "quarter"]), count: z.number().int().min(2).max(8) });

function periods(s: Stats, g: z.infer<typeof P>["granularity"], count: number): PeriodTop[] {
  const tc = s.time_capsule!;
  const list: PeriodTop[] = g === "year"
    ? tc.years.map((y) => ({ period: String(y.year), plays: y.plays, track: y.tracks[0] ?? null, artist: y.artists[0] ?? null }))
    : g === "quarter" ? tc.quarter_tops ?? [] : tc.season_tops;
  return list.filter((p) => p.track).slice(-count);
}

export default defineSlide<z.infer<typeof P>>({
  id: "time-capsule",
  title: "Time capsule",
  requires: ["time_capsule"],
  available: (s, p) => periods(s, p.granularity, p.count).length >= 2,
  params: P,
  defaultParams: { granularity: "season", count: 6 },
  durationInFrames: (_s, p) => 120 + p.count * 12,
  videoSafe: true,
  caption: (s, p) => {
    const first = periods(s, p.granularity, p.count)[0];
    return `Back in ${titleCase(first.period)}, you couldn't stop playing “${first.track!.track}”.`;
  },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const list = periods(stats, params.granularity, params.count);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Time capsule</Kicker>
        <Display theme={theme} size={96} style={{ ...enter(frame, 8), marginBottom: 60 }}>
          Since {stats.time_capsule!.from_year}
        </Display>
        <Rows theme={theme} enter={enter} start={22} size={params.count > 6 ? 110 : 130} ranks={false} items={list.map((p) => ({
          title: p.track!.track, subtitle: `${titleCase(p.period)} · ${p.track!.artist}`, meta: `${int(p.track!.plays)} plays`,
          cover: p.track!.cover, coverLabel: p.track!.album ?? p.track!.track,
        }))} />
      </Page>
    );
  },
});
