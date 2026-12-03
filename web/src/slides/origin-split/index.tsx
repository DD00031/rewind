import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { int, monthName, pct } from "../../lib/format";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

const own = (t: Record<string, number>) => {
  const all = (t.spotify ?? 0) + (t.navidrome ?? 0) + (t.other ?? 0);
  return all ? (t.navidrome ?? 0) / all : 0;
};

export default defineSlide({
  id: "origin-split",
  title: "Own library vs streaming",
  requires: ["origin_split"],
  available: (s) => (s.origin_split?.months.length ?? 0) > 0,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 170,
  videoSafe: true,
  caption: (s) => `${pct(own(s.origin_split!.totals))} of your plays came from your own library.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const o = stats.origin_split!;
    const months = o.months;
    const max = Math.max(...months.map((m) => m.spotify + m.navidrome + m.other), 1);
    const colors = { navidrome: theme.accent, spotify: theme.accent2, other: theme.muted };
    const H = 560;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Where your music came from</Kicker>
        <Display theme={theme} size={200} style={{ ...enter(frame, 8), color: theme.accent, marginTop: 20 }}>{pct(own(o.totals))}</Display>
        <div style={{ ...enter(frame, 14), fontSize: 50, marginBottom: 70 }}>from your own library</div>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 10, height: H }}>
          {months.map((m, i) => {
            const k = progress(frame, 24 + i * 3, 24);
            const total = m.spotify + m.navidrome + m.other;
            return (
              <div key={m.month} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
                <div style={{ width: "100%", height: (total / max) * H * k, display: "flex", flexDirection: "column-reverse", borderRadius: 8, overflow: "hidden" }}>
                  {(["navidrome", "spotify", "other"] as const).map((key) => (
                    <div key={key} style={{ height: `${total ? (m[key] / total) * 100 : 0}%`, background: colors[key] }} />
                  ))}
                </div>
                <div style={{ fontSize: 22, color: theme.muted }}>{monthName(m.month, true).slice(0, 1)}</div>
              </div>
            );
          })}
        </div>
        <div style={{ ...enter(frame, 70), display: "flex", gap: 40, marginTop: 40, fontSize: 32, flexWrap: "wrap" }}>
          {(["navidrome", "spotify", "other"] as const).filter((k) => (o.totals[k] ?? 0) > 0).map((k) => (
            <span key={k} style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <span style={{ width: 24, height: 24, borderRadius: 6, background: colors[k] }} />
              {k === "navidrome" ? "Your library" : k === "spotify" ? "Streaming" : "Other"} · {int(o.totals[k])}
            </span>
          ))}
        </div>
      </Page>
    );
  },
});
