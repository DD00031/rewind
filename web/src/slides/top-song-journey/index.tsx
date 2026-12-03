import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { int, monthName } from "../../lib/format";
import { defineSlide } from "../types";
import { Cover, Display, Kicker, Page } from "../ui";

const W = 888, H = 560;

export default defineSlide({
  id: "top-song-journey",
  title: "Your #1 song's year",
  requires: ["journey"],
  available: (s) => !!s.journey?.top_track && s.journey.months.length >= 3,
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 180,
  videoSafe: true,
  audio: (s) => (s.journey?.top_track?.clip ? { src: s.journey.top_track.clip } : null),
  caption: (s) => {
    const j = s.journey!;
    const peak = j.top_track_plays.indexOf(Math.max(...j.top_track_plays));
    return `“${j.top_track!.track}” peaked in ${monthName(j.months[peak])}, with ${j.top_track_plays[peak]} plays.`;
  },
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const j = stats.journey!;
    const v = j.top_track_plays;
    const max = Math.max(1, ...v);
    const peak = v.indexOf(max);
    const x = (i: number) => (i / Math.max(1, v.length - 1)) * W;
    const y = (n: number) => H - (n / max) * (H - 40);
    const d = v.map((n, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(n).toFixed(1)}`).join("");
    const area = `${d}L${W},${H}L0,${H}Z`;
    const p = progress(frame, 30, 70);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your #1 song's year</Kicker>
        <div style={{ ...enter(frame, 8), display: "flex", alignItems: "center", gap: 32, margin: "30px 0 70px" }}>
          <Cover src={j.top_track!.cover} label={j.top_track!.track} size={170} theme={theme} />
          <div style={{ minWidth: 0 }}>
            <Display theme={theme} size={86}>{j.top_track!.track}</Display>
            <div style={{ fontSize: 42, color: theme.muted, marginTop: 8 }}>{j.top_track!.artist}</div>
          </div>
        </div>
        <svg width={W} height={H + 70} style={{ overflow: "visible" }}>
          <defs>
            <clipPath id="reveal"><rect x={0} y={-60} width={W * p} height={H + 130} /></clipPath>
            <linearGradient id="fill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0" stopColor={theme.accent} stopOpacity={0.35} />
              <stop offset="1" stopColor={theme.accent} stopOpacity={0} />
            </linearGradient>
          </defs>
          <g clipPath="url(#reveal)">
            <path d={area} fill="url(#fill)" />
            <path d={d} fill="none" stroke={theme.accent} strokeWidth={8} strokeLinejoin="round" strokeLinecap="round" />
          </g>
          {j.months.map((m, i) => (
            <text key={m} x={x(i)} y={H + 55} fill={theme.muted} fontSize={30} textAnchor="middle" fontFamily={theme.fontBody}>
              {monthName(m, true)[0]}
            </text>
          ))}
          <g style={{ opacity: progress(frame, 95, 15) }}>
            <circle cx={x(peak)} cy={y(max)} r={16} fill={theme.accent2} />
            <text x={Math.min(Math.max(x(peak), 120), W - 120)} y={y(max) - 34} fill={theme.fg} fontSize={38} fontWeight={700}
              textAnchor="middle" fontFamily={theme.fontBody}>{int(max)} plays in {monthName(j.months[peak], true)}</text>
          </g>
        </svg>
      </Page>
    );
  },
});
