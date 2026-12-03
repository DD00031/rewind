import { useState } from "react";
import { useCurrentFrame } from "remotion";
import { z } from "zod";
import { enter } from "../../lib/anim";
import { int, seededShuffle } from "../../lib/format";
import type { Stats } from "../../types/stats";
import { defineSlide } from "../types";
import { Display, Kicker, Page } from "../ui";

function options(s: Stats, n: number) {
  const tracks = s.tops!.tracks.slice(0, Math.max(n, 6));
  const pool = seededShuffle(tracks.slice(1), Number(s.meta.year ?? 7)).slice(0, n - 1);
  return seededShuffle([tracks[0], ...pool], Number(s.meta.year ?? 7) + 1);
}

export default defineSlide({
  id: "top-song-quiz",
  title: "Guess your top song",
  requires: ["tops"],
  available: (s) => (s.tops?.tracks.length ?? 0) >= 4,
  params: z.object({ choices: z.number().int().min(2).max(4) }),
  defaultParams: { choices: 4 },
  durationInFrames: () => 90,
  videoSafe: false, // needs a viewer to answer
  Component: ({ theme }) => {
    const frame = useCurrentFrame();
    return (
      <Page theme={theme} style={{ justifyContent: "flex-start", paddingTop: 260 }}>
        <Kicker theme={theme} style={enter(frame, 2)}>Quick quiz</Kicker>
        <Display theme={theme} size={96} style={{ ...enter(frame, 8), margin: "20px 0 0" }}>
          Which song did you play the most?
        </Display>
      </Page>
    );
  },
  Interactive: ({ stats, params, theme, onDone }) => {
    const [picked, setPicked] = useState<number | null>(null);
    const opts = options(stats, params.choices);
    const top = stats.tops!.tracks[0];
    const pick = (i: number) => {
      if (picked !== null) return;
      setPicked(i);
      setTimeout(onDone, 2200);
    };
    return (
      <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", justifyContent: "flex-end",
        padding: "0 7% 12%", gap: "1.6vh", fontFamily: theme.fontBody }}>
        {opts.map((t, i) => {
          const right = t.track === top.track && t.artist === top.artist;
          const bg = picked === null ? `${theme.surface}ee` : right ? "#2e9d5b" : picked === i ? "#b3412f" : `${theme.surface}aa`;
          return (
            <button key={i} onClick={() => pick(i)} style={{ font: "inherit", fontSize: "clamp(14px, 2.2vh, 20px)", fontWeight: 600,
              color: theme.fg, background: bg, border: 0, borderRadius: 14, padding: "1.6vh 4%", textAlign: "left", cursor: "pointer" }}>
              {t.track} <span style={{ opacity: 0.7, fontWeight: 400 }}>· {t.artist}</span>
            </button>
          );
        })}
        <div style={{ minHeight: "3vh", textAlign: "center", color: theme.fg, fontSize: "clamp(13px, 2vh, 18px)" }}>
          {picked !== null && (opts[picked].track === top.track
            ? `Yes! You played it ${int(top.plays)} times.`
            : `It was “${top.track}”, ${int(top.plays)} plays.`)}
        </div>
      </div>
    );
  },
});
