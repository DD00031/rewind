import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { monthName } from "../../lib/format";
import type { TrackRef } from "../../types/stats";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

const W = 888, H = 440;

export default defineSlide({
  id: "mood-energy",
  title: "Mood & energy",
  requires: ["mood_energy"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 190,
  videoSafe: true,
  audio: (s) => (s.mood_energy?.most_energetic?.clip ? { src: s.mood_energy.most_energetic.clip } : null),
  caption: (s) => {
    const m = s.mood_energy!;
    return `Your energy peaked in ${monthName(m.peak_energy_month)} and dipped in ${monthName(m.calmest_month)}.`;
  },
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const m = stats.mood_energy!;
    const n = m.months.length;
    const x = (i: number) => (i / Math.max(1, n - 1)) * W;
    // Scale to the year's range (with some air) so month-to-month changes are visible.
    const vals = m.months.flatMap((q) => [q.energy, q.valence]);
    const lo = Math.max(0, Math.min(...vals) - 0.08);
    const hi = Math.min(1, Math.max(...vals) + 0.08);
    const y = (v: number) => H - ((v - lo) / Math.max(0.05, hi - lo)) * H;
    const line = (key: "energy" | "valence") => m.months.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[key]).toFixed(1)}`).join("");
    const p = progress(frame, 26, 70);
    const peak = m.months.findIndex((q) => q.month === m.peak_energy_month);
    const Pick = ({ label, t, at }: { label: string; t: TrackRef | null | undefined; at: number }) => t ? (
      <div style={{ ...enter(frame, at), display: "flex", alignItems: "center", gap: 24, minWidth: 0, flex: 1 }}>
        <Cover src={t.cover} label={t.album ?? t.track} size={120} theme={theme} />
        <div style={{ minWidth: 0 }}>
          <div style={{ fontSize: 26, color: theme.muted }}>{label}</div>
          <div style={{ ...clampText, fontSize: 36, fontWeight: 700 }}>{t.track}</div>
          <div style={{ ...clampText, fontSize: 28, color: theme.muted }}>{t.artist}</div>
        </div>
      </div>
    ) : null;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Mood & energy</Kicker>
        <Display theme={theme} size={92} style={{ ...enter(frame, 8), marginBottom: 20 }}>
          Peak energy in <span style={{ color: theme.accent }}>{monthName(m.peak_energy_month)}</span>
        </Display>
        <div style={{ ...enter(frame, 14), display: "flex", gap: 36, fontSize: 30, marginBottom: 40 }}>
          <span style={{ color: theme.accent }}>━ energy</span>
          <span style={{ color: theme.accent2 }}>━ mood</span>
        </div>
        <svg width={W} height={H + 60} style={{ overflow: "visible" }}>
          <defs><clipPath id="mood-reveal"><rect x={-20} y={-40} width={(W + 40) * p} height={H + 120} /></clipPath></defs>
          {[0.25, 0.5, 0.75].map((g) => <line key={g} x1={0} x2={W} y1={H * g} y2={H * g} stroke={theme.muted} strokeOpacity={0.2} strokeDasharray="6 10" />)}
          <g clipPath="url(#mood-reveal)">
            <path d={line("valence")} fill="none" stroke={theme.accent2} strokeWidth={7} strokeLinejoin="round" strokeLinecap="round" />
            <path d={line("energy")} fill="none" stroke={theme.accent} strokeWidth={9} strokeLinejoin="round" strokeLinecap="round" />
          </g>
          {peak >= 0 && <circle cx={x(peak)} cy={y(m.months[peak].energy)} r={15 * progress(frame, 96, 10)} fill={theme.accent} />}
          {m.months.map((q, i) => (
            <text key={q.month} x={x(i)} y={H + 50} fill={theme.muted} fontSize={28} textAnchor="middle" fontFamily={theme.fontBody}>
              {monthName(q.month, true)[0]}
            </text>
          ))}
          <text x={-6} y={10} fill={theme.muted} fontSize={24} textAnchor="end" fontFamily={theme.fontBody}>high</text>
          <text x={-6} y={H} fill={theme.muted} fontSize={24} textAnchor="end" fontFamily={theme.fontBody}>low</text>
        </svg>
        <div style={{ display: "flex", gap: 30, marginTop: 70 }}>
          <Pick label="Most energetic" t={m.most_energetic} at={100} />
          <Pick label="Calmest" t={m.calmest} at={110} />
        </div>
      </Page>
    );
  },
});
