import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

export default defineSlide({
  id: "year-as-book",
  title: "Your year as a book",
  requires: ["book"],
  params: z.object({}),
  defaultParams: {},
  durationInFrames: (s) => 140 + (s.book?.chapters.length ?? 0) * 12,
  videoSafe: true,
  caption: (s) => `If your year were a book, it would be called “${s.book!.title}”.`,
  Component: ({ stats, theme }) => {
    const frame = useCurrentFrame();
    const b = stats.book!;
    const pal = stats.palette ?? [theme.surface, theme.accent];
    return (
      <Page theme={theme} style={{ justifyContent: "center" }}>
        <Kicker theme={theme} style={enter(frame, 2)}>If your year were a book</Kicker>
        <div style={{ display: "flex", gap: 56, alignItems: "flex-start", marginTop: 50 }}>
          <div style={{
            ...enter(frame, 8, 22, 120), width: 440, height: 640, flexShrink: 0, borderRadius: "8px 22px 22px 8px", padding: "56px 40px",
            background: `linear-gradient(170deg, ${pal[1] ?? theme.accent}, ${pal[0]})`, color: "#fff", display: "flex", flexDirection: "column",
            boxShadow: "inset 14px 0 0 rgba(0,0,0,.25), 0 30px 70px rgba(0,0,0,.5)",
          }}>
            <Display theme={theme} size={b.title.length > 14 ? 58 : 76} style={{ color: "#fff" }}>{b.title}</Display>
            <div style={{ fontSize: 26, marginTop: 24, opacity: 0.85, lineHeight: 1.35 }}>{b.subtitle}</div>
            <div style={{ marginTop: "auto", fontSize: 26, letterSpacing: 4, opacity: 0.85 }}>{String(stats.meta.year ?? stats.meta.label)}</div>
          </div>
          <div style={{ flex: 1, minWidth: 0, textAlign: "left" }}>
            <div style={{ ...enter(frame, 36), fontSize: 34, color: theme.muted, fontWeight: 600, marginBottom: 24 }}>Contents</div>
            {b.chapters.map((c, i) => (
              <div key={i} style={{ ...enter(frame, 44 + i * 10), marginBottom: 26 }}>
                <div style={{ fontSize: 28, color: theme.accent, fontWeight: 700 }}>Chapter {i + 1}</div>
                <div style={{ fontSize: 40, fontWeight: 700, lineHeight: 1.2 }}>{c}</div>
              </div>
            ))}
          </div>
        </div>
      </Page>
    );
  },
});
