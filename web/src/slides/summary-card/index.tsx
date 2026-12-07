import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { useMedia } from "../../lib/media";
import { int, titleCase } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, fitSize, pop } from "../ui";

export default defineSlide({
  id: "summary-card",
  title: "Summary card",
  requires: ["totals", "tops"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 210,
  videoSafe: true,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const tops = stats.tops!;
    const t = stats.totals!;
    const [c1, c2, c3] = theme.scenes[0];
    const label = (s: string) => <div style={{ fontSize: 30, color: theme.muted, fontWeight: 700, letterSpacing: 0.5, marginBottom: 14 }}>{s}</div>;
    const list = (title: string, items: string[], start: number) => (
      <div style={{ ...enter(frame, start), minWidth: 0 }}>
        {label(title)}
        {items.map((s, i) => (
          <div key={i} style={{ ...clampText, fontSize: 42, fontWeight: 700, lineHeight: 1.55 }}>
            <span style={{ color: theme.muted, marginRight: 16, fontWeight: 600 }}>{i + 1}</span>{s}
          </div>
        ))}
      </div>
    );
    const top = tops.artists[0];
    const art = useMedia()(stats.ai?.art?.background);
    const year = stats.meta.year ?? stats.meta.label;
    return (
      <div style={{ position: "absolute", inset: 0, padding: "120px 70px 220px", display: "flex", fontFamily: theme.fontBody, color: theme.fg }}>
        <div style={{ ...pop(frame, 0, 22, 0.9), flex: 1, borderRadius: 44, overflow: "hidden", display: "flex", flexDirection: "column",
          background: theme.light ? theme.surface : "#0d0c10", boxShadow: "0 40px 120px rgba(0,0,0,.5)" }}>
          {/* the colourful top half, with the top artist in front */}
          <div style={{ position: "relative", height: 720, display: "flex", alignItems: "center", justifyContent: "center",
            background: art ? `url(${art}) center / cover` : `radial-gradient(circle at 20% 15%, ${c1}, transparent 60%), radial-gradient(circle at 85% 80%, ${c2}, transparent 55%), radial-gradient(circle at 80% 10%, ${c3 ?? c1}, transparent 45%), ${theme.surface}` }}>
            {top && <Cover src={top.image ?? top.cover} label={top.artist} size={500} theme={theme} radius={12} shadow style={pop(frame, 8, 22, 0.85)} />}
          </div>
          <div style={{ flex: 1, padding: "56px 64px 48px", display: "flex", flexDirection: "column" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40 }}>
              {list("Top artists", tops.artists.slice(0, 5).map((a) => a.artist), 20)}
              {list("Top songs", tops.tracks.slice(0, 5).map((s) => s.track), 26)}
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40, marginTop: 56, ...enter(frame, 34) }}>
              <div>
                {label("Minutes listened")}
                <Display theme={theme} size={fitSize(int(t.minutes), 76, 380, 0.74)} style={{ color: theme.accent }}>{int(t.minutes)}</Display>
              </div>
              {tops.genres?.[0] && (
                <div style={{ minWidth: 0 }}>
                  {label("Top genre")}
                  <Display theme={theme} size={Math.max(40, fitSize(titleCase(tops.genres[0].genre), 64, 380))} style={{ ...clampText, lineHeight: 1.15 }}>{titleCase(tops.genres[0].genre)}</Display>
                </div>
              )}
            </div>
            <div style={{ marginTop: "auto", display: "flex", justifyContent: "space-between", alignItems: "baseline", ...enter(frame, 44) }}>
              <Display theme={theme} size={44}>{year} <span style={{ color: theme.accent }}>Rewind</span></Display>
              <div style={{ fontSize: 28, color: theme.muted, fontWeight: 600 }}>{stats.meta.range_from.slice(0, 4) === stats.meta.range_to.slice(0, 4) ? "self-hosted" : `${stats.meta.range_from.slice(0, 4)}–${stats.meta.range_to.slice(0, 4)}`}</div>
            </div>
          </div>
        </div>
      </div>
    );
  },
});
