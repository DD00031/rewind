import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter, progress } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

const LABELS: Record<string, string> = {
  explorer: "Explorer", devotee: "Devotee", night_owl: "Night shift", early_bird: "Sunrise set",
  marathoner: "Marathoner", shapeshifter: "Shapeshifter",
};

export default defineSlide({
  id: "sound-status",
  title: "Sound status",
  requires: ["sound_status"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: () => 180,
  videoSafe: true,
  caption: (s) => `That makes you ${s.sound_status!.title}.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const st = stats.sound_status!;
    const scores = Object.entries(st.scores).sort((a, b) => b[1] - a[1]);
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Your sound status</Kicker>
        <Display theme={theme} size={140} style={{ ...enter(frame, 10, 20, 100), color: theme.accent, margin: "24px 0 40px" }}>
          {st.title}
        </Display>
        <div style={{ ...enter(frame, 30), fontSize: 50, lineHeight: 1.35 }}>{st.text}</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 26, marginTop: 90 }}>
          {scores.map(([k, v], i) => (
            <div key={k} style={{ ...enter(frame, 60 + i * 6), display: "flex", alignItems: "center", gap: 24 }}>
              <div style={{ width: 300, fontSize: 36, color: k === st.status ? theme.fg : theme.muted, fontWeight: k === st.status ? 700 : 500 }}>
                {LABELS[k] ?? k}
              </div>
              <div style={{ flex: 1, height: 18, borderRadius: 9, background: theme.surface }}>
                <div style={{ height: "100%", borderRadius: 9, width: `${v * progress(frame, 64 + i * 6, 30) * 100}%`,
                  background: k === st.status ? theme.accent : theme.muted }} />
              </div>
            </div>
          ))}
        </div>
      </Page>
    );
  },
});
