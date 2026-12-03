import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int } from "../../lib/format";
import { defineSlide } from "../types";
import { clampText, Cover, Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "top-albums",
  title: "Top albums",
  requires: ["tops"],
  available: (s) => (s.tops?.albums.length ?? 0) > 0,
  params: z.object({ count: z.number().int().min(1).max(4) }),
  defaultParams: { count: 4 },
  durationInFrames: () => 165,
  videoSafe: true,
  caption: (s) => `${s.tops!.albums[0].album} was your album of the year.`,
  Component: ({ stats, params, theme }) => {
    const frame = useCurrentFrame();
    const albums = stats.tops!.albums.slice(0, params.count);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your top albums</Kicker>
        <Display theme={theme} size={100} style={{ ...enter(frame, 8), marginBottom: 70 }}>Front to back</Display>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 48 }}>
          {albums.map((a, i) => (
            <div key={i} style={{ ...enter(frame, 22 + i * 12, 18, 90), minWidth: 0 }}>
              <div style={{ position: "relative" }}>
                <Cover src={a.cover} label={a.album} size={420} theme={theme} radius={16} />
                <Display theme={theme} size={64} style={{ position: "absolute", left: 18, top: 14, color: i === 0 ? theme.accent : theme.fg,
                  textShadow: "0 2px 18px rgba(0,0,0,.6)" }}>{i + 1}</Display>
              </div>
              <div style={{ ...clampText, fontSize: 42, fontWeight: 700, marginTop: 18 }}>{a.album}</div>
              <div style={{ ...clampText, fontSize: 34, color: theme.muted, marginTop: 4 }}>{a.artist} · {int(a.plays)} plays</div>
            </div>
          ))}
        </div>
      </Page>
    );
  },
});
