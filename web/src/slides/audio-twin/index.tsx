import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "audio-twin",
  title: "Audio twin",
  requires: ["audio_twin"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 170,
  videoSafe: true,
  caption: (s) => {
    const t = s.audio_twin!;
    return t.top_track
      ? `Your twin's tip for you: “${t.top_track.track}” by ${t.top_track.artist}.`
      : "Someone out there hears the world the way you do.";
  },
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const t = stats.audio_twin!;
    const r = 150, c = 2 * Math.PI * r;
    const p = progress(frame, 20, 45) * t.similarity;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your audio twin on ListenBrainz</Kicker>
        <Display theme={theme} size={t.user_name.length > 14 ? 90 : 120} style={{ ...enter(frame, 8), color: theme.accent, margin: "24px 0 60px" }}>
          @{t.user_name}
        </Display>
        <div style={{ ...enter(frame, 16), display: "flex", alignItems: "center", gap: 50 }}>
          <svg width={2 * r + 40} height={2 * r + 40}>
            <circle cx={r + 20} cy={r + 20} r={r} fill="none" stroke={theme.surface} strokeWidth={26} />
            <circle cx={r + 20} cy={r + 20} r={r} fill="none" stroke={theme.accent} strokeWidth={26} strokeLinecap="round"
              strokeDasharray={`${c * p} ${c}`} transform={`rotate(-90 ${r + 20} ${r + 20})`} />
            <text x={r + 20} y={r + 42} textAnchor="middle" fill={theme.fg} fontSize={76} fontWeight={700} fontFamily={theme.fontDisplay}>
              {Math.round(p * 100)}%
            </text>
          </svg>
          <div style={{ fontSize: 44, lineHeight: 1.35, color: theme.muted, flex: 1 }}>similar to you, the closest match of everyone on ListenBrainz.</div>
        </div>
        {t.top_track && (
          <div style={{ ...enter(frame, 70), marginTop: 80 }}>
            <Kicker theme={theme} style={{ fontSize: 36 }}>Their favourite you might not know</Kicker>
            <div style={{ fontSize: 60, fontWeight: 700, marginTop: 12 }}>{t.top_track.track}</div>
            <div style={{ fontSize: 42, color: theme.muted, marginTop: 6 }}>{t.top_track.artist}</div>
          </div>
        )}
        {t.shared_artists.length > 0 && (
          <div style={{ ...enter(frame, 95), fontSize: 40, color: theme.muted, marginTop: 60, lineHeight: 1.45 }}>
            You both love <span style={{ color: theme.fg }}>{t.shared_artists.slice(0, 3).join(", ")}</span>.
          </div>
        )}
      </Page>
    );
  },
});
