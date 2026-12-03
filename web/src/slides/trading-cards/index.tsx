import { interpolate, useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { useMedia } from "../../lib/media";
import { int } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "trading-cards",
  title: "Trading cards",
  requires: ["tops"],
  available: (s) => (s.tops?.artists.length ?? 0) >= 3,
  params: z.object({ count: z.number().int().min(1).max(3) }),
  defaultParams: { count: 3 },
  durationInFrames: () => 190,
  videoSafe: true,
  caption: () => "Your top three, collected.",
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const media = useMedia();
    const artists = stats.tops!.artists.slice(0, params.count);
    const streak = (name: string) => stats.loyalty?.artist_streaks.find((s) => s.artist === name)?.days;
    const art = (name: string) => media(stats.ai?.art?.[name]);
    // podium: #2 left, #1 centre (bigger, raised), #3 right
    const order = artists.length === 3 ? [1, 0, 2] : artists.map((_, i) => i);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your trading cards</Kicker>
        <Display theme={theme} size={96} style={{ ...enter(frame, 8), marginBottom: 90 }}>The collection</Display>
        <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "center", gap: 18 }}>
          {order.map((i) => {
            const a = artists[i];
            const first = i === 0;
            const W = first ? 340 : 290;
            const t = progress(frame, 18 + (artists.length - 1 - i) * 14, 24);
            const tilt = artists.length === 3 && !first ? (i === 1 ? -5 : 5) : 0;
            const pal = a.palette ?? [theme.surface, theme.accent];
            const s = streak(a.artist);
            return (
              <div key={a.artist} style={{
                width: W, flexShrink: 0, borderRadius: 26, padding: 18, color: "#fff", marginBottom: first ? 90 : 0,
                transform: `translateY(${(1 - t) * 1100}px) rotate(${interpolate(t, [0, 1], [tilt * 4, tilt])}deg)`,
                // generated card art (`rewind ai --only images`) under a tint of the cover palette
                background: art(a.artist)
                  ? `linear-gradient(160deg, ${pal[0]}aa, ${theme.bg}ee 80%), url(${art(a.artist)}) center / cover`
                  : `linear-gradient(160deg, ${pal[0]}, ${pal[1] ?? theme.bg} 75%, ${theme.bg})`,
                boxShadow: "0 24px 60px rgba(0,0,0,.55)", border: `3px solid ${first ? theme.accent : "#ffffff33"}`,
              }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontFamily: theme.fontDisplay, fontWeight: 700, fontSize: first ? 40 : 34 }}>
                  <span>#{i + 1}</span><span style={{ opacity: 0.75, fontSize: 24, alignSelf: "center" }}>{stats.meta.year ?? stats.meta.label}</span>
                </div>
                <Cover src={a.image ?? a.cover} label={a.artist} size={W - 36} theme={theme} radius={16} style={{ marginTop: 12 }} />
                <div style={{ ...clampText, fontFamily: theme.fontDisplay, fontWeight: 700, fontSize: first ? 38 : 32, marginTop: 14 }}>{a.artist}</div>
                <div style={{ fontSize: first ? 28 : 25, lineHeight: 1.45, marginTop: 8, opacity: 0.92 }}>
                  <div>{int(a.plays)} plays</div>
                  <div>{int(a.minutes)} min</div>
                  {s ? <div>{s}-day streak</div> : null}
                </div>
              </div>
            );
          })}
        </div>
      </Page>
    );
  },
});
