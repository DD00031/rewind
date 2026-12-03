import { interpolate, useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int, pct } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

const HERO = 90; // frames the #1 artist is on screen alone

export default defineSlide({
  id: "top-artists",
  title: "Top artists",
  requires: ["tops"],
  available: (s) => (s.tops?.artists.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(10), with_audio: z.boolean() }),
  defaultParams: { count: 5, with_audio: true },
  durationInFrames: (_s, p) => HERO + 90 + p.count * 12,
  videoSafe: true,
  audio: (s, p) => {
    if (!p.with_audio) return null;
    const top = s.tops?.artists[0]?.artist;
    const clip = s.tops?.tracks.find((t) => t.artist === top && t.clip)?.clip;
    return clip ? { src: clip } : null;
  },
  caption: (s) => { const a = s.tops!.artists[0]; return s.totals ? `${a.artist} took up ${pct(a.plays / s.totals.plays)} of everything you played.` : `${a.artist} was your artist of the year.`; },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const artists = stats.tops!.artists.slice(0, params.count);
    const top = artists[0];
    const share = stats.totals ? top.plays / stats.totals.plays : null;
    const heroOut = interpolate(frame, [HERO - 10, HERO + 6], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return (
      <>
        <Page theme={theme} style={{ justifyContent: "center", alignItems: "flex-start", opacity: heroOut }}>
          <Kicker theme={theme} style={enter(frame, 2)}>Your #1 artist</Kicker>
          <Cover src={top.image ?? top.cover} label={top.artist} size={640} theme={theme} radius={24} style={{ ...enter(frame, 8, 20, 120), margin: "40px 0" }} />
          <Display theme={theme} size={top.artist.length > 16 ? 96 : 130} style={{ ...enter(frame, 18), color: theme.accent }}>{top.artist}</Display>
          <div style={{ ...enter(frame, 30), fontSize: 46, marginTop: 24, color: theme.muted }}>
            {int(top.minutes)} minutes{share ? `, ${Math.round(share * 100)}% of everything you played` : ""}
          </div>
        </Page>
        {frame > HERO - 10 && (
          <Page theme={theme} style={{ justifyContent: "center" }}>
            <Kicker theme={theme} style={enter(frame, HERO)}>Your top artists</Kicker>
            <div style={{ display: "flex", flexDirection: "column", gap: 44, marginTop: 70 }}>
              {artists.map((a, i) => (
                <div key={i} style={{ ...enter(frame, HERO + 8 + i * 10), display: "flex", alignItems: "center", gap: 36 }}>
                  <Display theme={theme} size={70} style={{ width: 90, color: i === 0 ? theme.accent : theme.muted }}>{i + 1}</Display>
                  <Cover src={a.image ?? a.cover} label={a.artist} size={150} theme={theme} radius={75} />
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div style={{ ...clampText, fontSize: 56, fontWeight: 700 }}>{a.artist}</div>
                    <div style={{ fontSize: 36, color: theme.muted, marginTop: 6 }}>{int(a.plays)} plays · {int(a.minutes)} min</div>
                  </div>
                </div>
              ))}
            </div>
          </Page>
        )}
      </>
    );
  },
});
