import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "top-tracks",
  title: "Top songs",
  requires: ["tops"],
  available: (s) => (s.tops?.tracks.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(10), with_audio: z.boolean() }),
  defaultParams: { count: 5, with_audio: true },
  durationInFrames: (_s, p) => 120 + p.count * 18,
  videoSafe: true,
  audio: (s, p) => {
    const clip = p.with_audio ? s.tops?.tracks[0]?.clip : null;
    return clip ? { src: clip } : null;
  },
  caption: (s) => { const t = s.tops!.tracks[0]; return `“${t.track}” by ${t.artist} was the one you came back to most: ${int(t.plays)} times.`; },
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const tracks = stats.tops!.tracks.slice(0, params.count);
    const size = params.count > 6 ? 120 : 170;
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your top songs</Kicker>
        <Display theme={theme} size={100} style={{ ...enter(frame, 8), marginBottom: 60 }}>On repeat</Display>
        <div style={{ display: "flex", flexDirection: "column", gap: params.count > 6 ? 26 : 40 }}>
          {tracks.map((t, i) => {
            const at = 24 + (tracks.length - 1 - i) * 14; // count down: #1 lands last
            return (
              <div key={i} style={{ ...enter(frame, at, 16, 80), display: "flex", alignItems: "center", gap: 36 }}>
                <Display theme={theme} size={70} style={{ width: 90, color: i === 0 ? theme.accent : theme.muted }}>{i + 1}</Display>
                <Cover src={t.cover} label={t.album ?? t.track} size={size} theme={theme} />
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div style={{ ...clampText, fontSize: 54, fontWeight: 700 }}>{t.track}</div>
                  <div style={{ ...clampText, fontSize: 40, color: theme.muted, marginTop: 6 }}>{t.artist}</div>
                  <div style={{ fontSize: 32, color: theme.accent2, marginTop: 6 }}>{int(t.plays)} plays</div>
                </div>
              </div>
            );
          })}
        </div>
      </Page>
    );
  },
});
