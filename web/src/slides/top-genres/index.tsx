import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { pct, titleCase } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "top-genres",
  title: "Top genres",
  requires: ["tops", "totals"],
  available: (s) => (s.tops?.genres?.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(8) }),
  defaultParams: { count: 5 },
  durationInFrames: () => 165,
  videoSafe: true,
  caption: (s) => { const g = s.tops!.genres!; return g.length > 1 ? `Mostly ${g[0].genre}, with a good dose of ${g[1].genre}.` : `Mostly ${g[0].genre}.`; },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const genres = stats.tops!.genres!.slice(0, params.count);
    const total = stats.totals!.plays;
    const max = genres[0].plays;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your top genres</Kicker>
        <Display theme={theme} size={110} style={{ ...enter(frame, 8), color: theme.accent, marginBottom: 90 }}>
          {titleCase(genres[0].genre)}
        </Display>
        <div style={{ display: "flex", flexDirection: "column", gap: 54 }}>
          {genres.map((g, i) => {
            const w = progress(frame, 24 + i * 10, 30) * (g.plays / max);
            return (
              <div key={i} style={enter(frame, 20 + i * 10)}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 46, fontWeight: 600, marginBottom: 14 }}>
                  <span>{titleCase(g.genre)}</span>
                  <span style={{ color: theme.muted }}>{pct(g.plays / total)}</span>
                </div>
                <div style={{ height: 26, borderRadius: 13, background: theme.surface }}>
                  <div style={{ height: "100%", width: `${w * 100}%`, borderRadius: 13, background: i === 0 ? theme.accent : theme.accent2, opacity: i === 0 ? 1 : 0.75 }} />
                </div>
              </div>
            );
          })}
        </div>
      </Page>
    );
  },
});
