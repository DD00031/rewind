import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, fitSize, Kicker, Lede, Page, pop, Teaser } from "../ui";

const LABELS: Record<string, string> = {
  explorer: "Explorer", devotee: "Devotee", night_owl: "Night shift", early_bird: "Sunrise set",
  marathoner: "Marathoner", shapeshifter: "Shapeshifter",
};

const REVEAL = 58;

export default defineSlide({
  id: "sound-status",
  title: "Sound status",
  requires: ["sound_status"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 230,
  minDurationInFrames: () => REVEAL + 90,
  videoSafe: true,
  caption: (s) => `That makes you ${s.sound_status!.title}.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const st = stats.sound_status!;
    const scores = Object.entries(st.scores).sort((a, b) => b[1] - a[1]);
    return (
      <>
        <Teaser theme={theme} title="You and your music had chemistry" sub="So, what's your sound status?" b={REVEAL} />
        {frame >= REVEAL - 2 && (
          <Page theme={theme}>
            <Kicker theme={theme} style={enter(frame, REVEAL + 2)}>Your sound status</Kicker>
            <Display theme={theme} size={Math.max(90, fitSize(st.title.split(" ").reduce((a, w) => (w.length > a.length ? w : a), ""), 160))} style={{ ...pop(frame, REVEAL + 8, 22, 0.7), color: theme.accent, margin: "30px 0 50px" }}>
              {st.title}
            </Display>
            <Lede theme={theme} style={enter(frame, REVEAL + 30)}>{st.text}</Lede>
            <div style={{ display: "flex", flexDirection: "column", gap: 24, marginTop: 90, width: "100%", textAlign: "left" }}>
              {scores.map(([k, v], i) => {
                const me = k === st.status;
                return (
                  <div key={k} style={{ ...enter(frame, REVEAL + 56 + i * 6, 14, 30), display: "flex", alignItems: "center", gap: 28 }}>
                    <div style={{ width: 290, fontSize: 36, color: me ? theme.fg : theme.muted, fontWeight: me ? 800 : 500 }}>{LABELS[k] ?? k}</div>
                    <div style={{ flex: 1, height: 16, borderRadius: 8, background: `${theme.fg}14` }}>
                      <div style={{ height: "100%", borderRadius: 8, width: `${v * progress(frame, REVEAL + 60 + i * 6, 30) * 100}%`,
                        background: me ? theme.accent : `${theme.fg}55` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </Page>
        )}
      </>
    );
  },
});
