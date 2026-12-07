import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, fitSize, Kicker, Lede, Page, pop, Teaser } from "../ui";

const REVEAL = 56;

export default defineSlide({
  id: "audio-twin",
  title: "Audio twin",
  requires: ["audio_twin"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 220,
  minDurationInFrames: () => REVEAL + 100,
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
    const r = 190, c = 2 * Math.PI * r;
    const p = progress(frame, REVEAL + 20, 45) * t.similarity;
    const name = `@${t.user_name}`;
    return (
      <>
        <Teaser theme={theme} title="Don't freak out, but you have a twin" sub="Sonically speaking." b={REVEAL} />
        {frame >= REVEAL - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, REVEAL + 2)}>Your audio twin on ListenBrainz</Kicker>
            <Display theme={theme} size={fitSize(name, 120)} style={{ ...pop(frame, REVEAL + 6, 20, 0.8), color: theme.accent, margin: "24px 0 60px" }}>
              {name}
            </Display>
            <svg width={2 * r + 40} height={2 * r + 40} style={pop(frame, REVEAL + 14, 20, 0.8)}>
              <circle cx={r + 20} cy={r + 20} r={r} fill="none" stroke={`${theme.fg}1f`} strokeWidth={30} />
              <circle cx={r + 20} cy={r + 20} r={r} fill="none" stroke={theme.accent} strokeWidth={30} strokeLinecap="round"
                strokeDasharray={`${c * p} ${c}`} transform={`rotate(-90 ${r + 20} ${r + 20})`} />
              <text x={r + 20} y={r + 50} textAnchor="middle" fill={theme.fg} fontSize={112} fontWeight={800}
                fontFamily={theme.fontDisplay} style={{ fontStretch: "125%" }}>
                {Math.round(p * 100)}%
              </text>
            </svg>
            <Lede theme={theme} style={{ ...enter(frame, REVEAL + 30), marginTop: 30, color: theme.muted }}>
              alike: the closest match of everyone on ListenBrainz.
            </Lede>
            {t.top_track && (
              <div style={{ ...enter(frame, REVEAL + 70), marginTop: 70 }}>
                <Kicker theme={theme} style={{ fontSize: 38 }}>From your twin's library</Kicker>
                <Display theme={theme} size={fitSize(t.top_track.track, 72)} style={{ marginTop: 16 }}>{t.top_track.track}</Display>
                <Lede theme={theme} style={{ marginTop: 10, color: theme.muted }}>{t.top_track.artist}</Lede>
              </div>
            )}
            {t.shared_artists.length > 0 && (
              <Lede theme={theme} style={{ ...enter(frame, REVEAL + 95), fontSize: 38, marginTop: 50 }}>
                You both love <span style={{ color: theme.accent, fontWeight: 700 }}>{t.shared_artists.slice(0, 3).join(", ")}</span>.
              </Lede>
            )}
          </Page>
        )}
      </>
    );
  },
});
