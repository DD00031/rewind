import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { int, pct, titleCase } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Display, Kicker, Page, Teaser } from "../ui";

const REVEAL = 60;

export default defineSlide({
  id: "top-genres",
  title: "Top genres",
  requires: ["tops", "totals"],
  available: (s) => (s.tops?.genres?.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(8) }),
  defaultParams: { count: 5 },
  durationInFrames: () => 200,
  minDurationInFrames: () => REVEAL + 80,
  videoSafe: true,
  caption: (s) => { const g = s.tops!.genres!; return g.length > 1 ? `Mostly ${g[0].genre}, with a good dose of ${g[1].genre}.` : `Mostly ${g[0].genre}.`; },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const genres = stats.tops!.genres!.slice(0, params.count);
    const count = stats.tops!.genre_count ?? stats.tops!.genres!.length;
    const total = stats.totals!.plays;
    const max = genres[0].plays;
    return (
      <>
        <Teaser theme={theme} b={REVEAL}
          title={count > 3 ? <>You jumped between <span style={{ color: theme.accent }}>{int(count)}</span> genres</> : "You know what you like"}
          sub={count > 3 ? "Your ears must be tired." : "And you stuck with it."} />
        {frame >= REVEAL - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, REVEAL + 2)}>Your top genres</Kicker>
            <div style={{ width: "100%", marginTop: 60, textAlign: "left" }}>
              {genres.map((g, i) => {
                const at = REVEAL + 10 + i * 9;
                const w = progress(frame, at + 6, 30) * (g.plays / max);
                const big = i === 0;
                return (
                  <div key={i} style={{ ...enter(frame, at, 16, 50), padding: big ? "34px 0" : "26px 0", borderBottom: `2px solid ${theme.fg}22` }}>
                    <div style={{ display: "flex", alignItems: "baseline", gap: 28 }}>
                      <Display theme={theme} size={big ? 64 : 48} style={{ width: 60, color: big ? theme.accent : theme.muted }}>{i + 1}</Display>
                      <Display theme={theme} size={big ? 92 : 64} style={{ ...clampText, flex: 1, color: big ? theme.accent : theme.fg }}>{titleCase(g.genre)}</Display>
                      <div style={{ fontSize: 40, fontWeight: 600, color: theme.muted }}>{pct(g.plays / total)}</div>
                    </div>
                    <div style={{ height: 8, borderRadius: 4, marginTop: 18, marginLeft: 88, background: `${theme.fg}14` }}>
                      <div style={{ height: "100%", width: `${w * 100}%`, borderRadius: 4, background: big ? theme.accent : theme.accent2 }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </Page>
        )}
      </>
    );
  },
});
