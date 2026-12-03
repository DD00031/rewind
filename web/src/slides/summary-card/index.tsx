import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { useMedia } from "../../lib/media";
import { int, titleCase } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display } from "../ui";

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
    const list = (title: string, items: string[], start: number) => (
      <div style={{ ...enter(frame, start), minWidth: 0 }}>
        <div style={{ fontSize: 34, color: theme.muted, fontWeight: 600, marginBottom: 16 }}>{title}</div>
        {items.map((s, i) => (
          <div key={i} style={{ ...clampText, fontSize: 40, fontWeight: 600, lineHeight: 1.45 }}>
            <span style={{ color: theme.muted, marginRight: 14 }}>{i + 1}</span>{s}
          </div>
        ))}
      </div>
    );
    const top = tops.artists[0];
    const art = useMedia()(stats.ai?.art?.background);
    return (
      <div style={{ position: "absolute", inset: 0, padding: 70, display: "flex", fontFamily: theme.fontBody, color: theme.fg }}>
        <div style={{ ...enter(frame, 0, 18, 100), flex: 1, borderRadius: 48, padding: 70, display: "flex", flexDirection: "column",
          background: art ? `linear-gradient(160deg, ${theme.surface}cc, ${theme.bg}f2 70%), url(${art}) center / cover`
            : `linear-gradient(160deg, ${theme.surface}, ${theme.bg})`, border: `2px solid ${theme.muted}33` }}>
          {top && <Cover src={top.image ?? top.cover} label={top.artist} size={560} theme={theme} radius={28} style={{ ...enter(frame, 10), alignSelf: "center" }} />}
          <Display theme={theme} size={92} style={{ ...enter(frame, 18), marginTop: 56 }}>
            {stats.meta.year ?? stats.meta.label} <span style={{ color: theme.accent }}>Rewind</span>
          </Display>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40, marginTop: 50 }}>
            {list("Top artists", tops.artists.slice(0, 5).map((a) => a.artist), 28)}
            {list("Top songs", tops.tracks.slice(0, 5).map((s) => s.track), 36)}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40, marginTop: "auto", ...enter(frame, 46) }}>
            <div>
              <div style={{ fontSize: 34, color: theme.muted, fontWeight: 600 }}>Minutes listened</div>
              <Display theme={theme} size={76} style={{ color: theme.accent, marginTop: 8 }}>{int(t.minutes)}</Display>
            </div>
            {tops.genres?.[0] && (
              <div>
                <div style={{ fontSize: 34, color: theme.muted, fontWeight: 600 }}>Top genre</div>
                <Display theme={theme} size={64} style={{ marginTop: 14, ...clampText }}>{titleCase(tops.genres[0].genre)}</Display>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  },
});
