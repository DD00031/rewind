import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int } from "../../lib/format";
import { defineSlide } from "../types";
import { ArtBackdrop, clampText, Cover, Display, Em, fitSize, Kicker, Lede, Page, phase, pop, Teaser } from "../ui";

const HERO = 60; // teaser, then the #1 album alone
const GRID = 165; // then the rest

export default defineSlide({
  id: "top-albums",
  title: "Top albums",
  requires: ["tops"],
  available: (s) => (s.tops?.albums.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(4) }),
  defaultParams: { count: 4 },
  durationInFrames: (s, p) => (Math.min(p.count, s.tops?.albums.length ?? 0) > 1 ? 290 : GRID + 10),
  minDurationInFrames: (s, p) => (Math.min(p.count, s.tops?.albums.length ?? 0) > 1 ? GRID + 60 : HERO + 60),
  videoSafe: true,
  caption: (s) => `${s.tops!.albums[0].album} was your album of the year.`,
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const albums = stats.tops!.albums.slice(0, params.count);
    const top = albums[0];
    const n = stats.totals?.unique_albums;
    const grid = albums.length > 1;
    return (
      <>
        <Teaser theme={theme} b={HERO}
          title={n ? <>You played <span style={{ color: theme.accent }}>{int(n)}</span> albums</> : "Some albums you played front to back"}
          sub="Dig through your crate to find your number one." />
        <ArtBackdrop src={top.cover} theme={theme} opacity={phase(frame, HERO - 6, grid ? GRID : Infinity, 18)} />
        {frame >= HERO - 2 && frame < GRID + 2 && (
          <Page theme={theme} style={{ opacity: grid ? phase(frame, HERO, GRID) : 1 }}>
            <Cover src={top.cover} label={top.album} size={660} theme={theme} radius={14} shadow style={pop(frame, HERO, 22, 0.8)} />
            <Kicker theme={theme} style={{ ...enter(frame, HERO + 14), marginTop: 70 }}>Your top album</Kicker>
            <Display theme={theme} size={Math.max(60, fitSize(top.album, 100))} style={{ ...enter(frame, HERO + 20), marginTop: 22 }}>{top.album}</Display>
            <Lede theme={theme} style={{ ...enter(frame, HERO + 28), marginTop: 18, color: theme.muted }}>{top.artist}</Lede>
            <Lede theme={theme} style={{ ...enter(frame, HERO + 40), marginTop: 30, fontSize: 40 }}>
              You played it <Em theme={theme}>{int(top.plays)} times</Em>, {int(top.minutes)} minutes in all.
            </Lede>
          </Page>
        )}
        {grid && frame >= GRID - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, GRID + 2)}>Your top albums</Kicker>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 48, marginTop: 60, textAlign: "left" }}>
              {albums.map((a, i) => (
                <div key={i} style={{ ...pop(frame, GRID + 8 + i * 8, 18, 0.85), minWidth: 0, width: 420 }}>
                  <div style={{ position: "relative" }}>
                    <Cover src={a.cover} label={a.album} size={420} theme={theme} radius={14} shadow />
                    <Display theme={theme} size={70} style={{ position: "absolute", left: 20, top: 16, color: i === 0 ? theme.accent : theme.fg,
                      textShadow: "0 2px 18px rgba(0,0,0,.6)" }}>{i + 1}</Display>
                  </div>
                  <div style={{ ...clampText, fontSize: 42, fontWeight: 700, marginTop: 20 }}>{a.album}</div>
                  <div style={{ ...clampText, fontSize: 34, color: theme.muted, marginTop: 4 }}>{a.artist} · {int(a.plays)} plays</div>
                </div>
              ))}
            </div>
          </Page>
        )}
      </>
    );
  },
});
