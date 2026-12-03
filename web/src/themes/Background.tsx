import { useContext } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import type { Theme } from ".";
import { Beats, pulseAt } from "../lib/beats";

const RIPPLE_LAG = 1.4; // frames per ring: a beat travels outward through the contour lines
const RIPPLE_PX = 16;

/** Contour-line field: rings around a few centres, wobbling slowly with the frame and rippling on the beat. */
function rings(cx: number, cy: number, count: number, seed: number, t: number, push: (k: number) => number): string[] {
  const paths: string[] = [];
  for (let k = 0; k < count; k++) {
    const pts: string[] = [];
    const base = 70 + k * 46 + push(k);
    for (let i = 0; i <= 72; i++) {
      const a = (i / 72) * Math.PI * 2;
      const r = base
        + 26 * Math.sin(3 * a + seed + k * 0.35 + t * 0.012)
        + 14 * Math.sin(5 * a - seed * 2 + k * 0.2 - t * 0.008);
      pts.push(`${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a) * 1.25).toFixed(1)}`);
    }
    paths.push(`M${pts.join("L")}Z`);
  }
  return paths;
}

export const Background: React.FC<{ theme: Theme; energy?: number }> = ({ theme, energy = 1 }) => {
  const frame = useCurrentFrame();
  const beats = useContext(Beats);
  const t = frame * energy;
  // Sound-reactive: each beat pushes the rings outward one after another, so it reads as a wave from the centre.
  const push = (k: number) => RIPPLE_PX * pulseAt(beats, frame - k * RIPPLE_LAG, 12);
  const glow = pulseAt(beats, frame, 10);
  return (
    <AbsoluteFill style={{ background: theme.bg }}>
      {theme.contours && (
        <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
          {[...rings(860, 380, 16, 1.3, t, push), ...rings(180, 1500, 18, 4.1, t, push)].map((d, i) => (
            <path key={i} d={d} fill="none" stroke={i % 5 === 0 ? theme.accent : theme.muted}
              strokeOpacity={(i % 5 === 0 ? 0.28 + 0.22 * glow : 0.14 + 0.06 * glow) * theme.contourStrength}
              strokeWidth={i % 5 === 0 ? 2.2 : 1.4} />
          ))}
        </svg>
      )}
    </AbsoluteFill>
  );
};
