import { interpolate, useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { useBeatPulse } from "../../lib/beats";
import { int, pct } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Em, fitSize, Kicker, Lede, Page, phase, pop, Teaser } from "../ui";

const TEASE = 56;
const HERO = 120; // frames the #1 artist is on screen alone

export default defineSlide({
  id: "top-artists",
  title: "Top artists",
  requires: ["tops"],
  available: (s) => (s.tops?.artists.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(10), with_audio: z.boolean() }),
  defaultParams: { count: 5, with_audio: true },
  durationInFrames: (_s, p) => TEASE + HERO + 100 + p.count * 10,
  minDurationInFrames: () => TEASE + HERO + 70,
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
    const pulse = useBeatPulse(10);
    const artists = stats.tops!.artists.slice(0, params.count);
    const top = artists[0];
    const share = stats.totals ? top.plays / stats.totals.plays : null;
    const listAt = TEASE + HERO;
    const n = stats.totals?.unique_artists;
    const spin = interpolate(frame, [TEASE, listAt], [0, 50]);
    return (
      <>
        <Teaser theme={theme} b={TEASE}
          title={n ? <>You listened to <span style={{ color: theme.accent }}>{int(n)}</span> artists</> : "So many artists"}
          sub="One of them meant the most." />
        {frame >= TEASE - 2 && frame < listAt + 2 && (
          <Page theme={theme} style={{ opacity: phase(frame, TEASE, listAt) }}>
            <div style={{ position: "relative", width: 700, height: 700, ...pop(frame, TEASE, 24, 0.7) }}>
              {/* a glowing ring that turns slowly and swells on the beat */}
              <div style={{ position: "absolute", inset: -26 - 8 * pulse, borderRadius: "50%",
                background: `conic-gradient(from ${spin}deg, ${theme.accent}, ${theme.accent2}, ${theme.accent})`,
                filter: `blur(${10 + 10 * pulse}px)`, opacity: 0.85 }} />
              <Cover src={top.image ?? top.cover} label={top.artist} size={700} theme={theme} radius={350} style={{ position: "relative" }} />
            </div>
            <Kicker theme={theme} style={{ ...enter(frame, TEASE + 16), marginTop: 80 }}>Your top artist</Kicker>
            <Display theme={theme} size={Math.max(64, fitSize(top.artist, 140))} style={{ ...enter(frame, TEASE + 22), marginTop: 20 }}>{top.artist}</Display>
            <Lede theme={theme} style={{ ...enter(frame, TEASE + 34), marginTop: 30 }}>
              <Em theme={theme}>{int(top.minutes)} minutes</Em> together{share ? <>, {Math.round(share * 100)}% of everything you played</> : ""}.
            </Lede>
          </Page>
        )}
        {frame >= listAt - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, listAt + 2)}>Your top artists</Kicker>
            <div style={{ display: "flex", flexDirection: "column", gap: 40, marginTop: 64, width: "100%", textAlign: "left" }}>
              {artists.map((a, i) => (
                <div key={i} style={{ ...enter(frame, listAt + 8 + i * 9, 14, 50), display: "flex", alignItems: "center", gap: 36 }}>
                  <Display theme={theme} size={60} style={{ width: 70, textAlign: "center", color: i === 0 ? theme.accent : theme.muted }}>{i + 1}</Display>
                  <Cover src={a.image ?? a.cover} label={a.artist} size={i === 0 ? 190 : 160} theme={theme} radius={95} shadow />
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <Display theme={theme} size={i === 0 ? 64 : 52} style={{ ...clampText, color: i === 0 ? theme.accent : theme.fg }}>{a.artist}</Display>
                    <div style={{ fontSize: 34, color: theme.muted, marginTop: 10 }}>{int(a.plays)} plays · {int(a.minutes)} min</div>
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
