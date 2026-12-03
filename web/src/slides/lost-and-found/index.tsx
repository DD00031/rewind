import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int, monthName } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Kicker, Page, Rows } from "../ui";

export default defineSlide({
  id: "lost-and-found",
  title: "Lost & found",
  requires: ["time_capsule"],
  available: (s) => (s.time_capsule?.lost_and_found.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(6) }),
  defaultParams: { count: 4 },
  durationInFrames: (_s, p) => 120 + p.count * 14,
  videoSafe: true,
  caption: (s) => {
    const l = s.time_capsule!.lost_and_found[0];
    return `Remember “${l.track.track}”? ${int(l.track.plays)} plays, then silence. Maybe it's time.`;
  },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const lost = stats.time_capsule!.lost_and_found.slice(0, params.count);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Lost & found</Kicker>
        <Display theme={theme} size={96} style={{ ...enter(frame, 8), marginBottom: 60 }}>Songs you used to love</Display>
        <Rows theme={theme} enter={enter} start={22} ranks={false} items={lost.map((l) => ({
          title: l.track.track, subtitle: l.track.artist, cover: l.track.cover, coverLabel: l.track.album ?? l.track.track,
          meta: `${int(l.track.plays)} plays · last in ${monthName(l.last_played.slice(0, 7), true)} ${l.last_played.slice(0, 4)}`,
        }))} />
      </Page>
    );
  },
});
