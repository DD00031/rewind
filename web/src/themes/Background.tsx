import { AbsoluteFill, useCurrentFrame } from "remotion";
import type { Theme } from ".";
import { useBeatPulse } from "../lib/beats";

/** Contour-line field: rings around a few centres, wobbling slowly with the frame. */
function rings(cx: number, cy: number, count: number, seed: number, frame: number): string[] {
  const paths: string[] = [];
  for (let k = 0; k < count; k++) {
    const pts: string[] = [];
    const base = 70 + k * 46;
    for (let i = 0; i <= 72; i++) {
      const a = (i / 72) * Math.PI * 2;
      const r = base
        + 26 * Math.sin(3 * a + seed + k * 0.35 + frame * 0.012)
        + 14 * Math.sin(5 * a - seed * 2 + k * 0.2 - frame * 0.008);
      pts.push(`${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a) * 1.25).toFixed(1)}`);
    }
    paths.push(`M${pts.join("L")}Z`);
  }
  return paths;
}

export const Background: React.FC<{ theme: Theme; energy?: number }> = ({ theme, energy = 1 }) => {
  const frame = useCurrentFrame() * energy;
  const pulse = useBeatPulse(10);
  return (
    <AbsoluteFill style={{ background: theme.bg }}>
      {theme.contours && (
        <svg width={1080} height={1920} viewBox="0 0 1080 1920"
          style={{ position: "absolute", inset: 0, transform: `scale(${1 + 0.012 * pulse})`, opacity: 0.8 + 0.2 * pulse }}>
          {[...rings(860, 380, 16, 1.3, frame), ...rings(180, 1500, 18, 4.1, frame)].map((d, i) => (
            <path key={i} d={d} fill="none" stroke={i % 5 === 0 ? theme.accent : theme.muted}
              strokeOpacity={i % 5 === 0 ? 0.28 : 0.14} strokeWidth={i % 5 === 0 ? 2.2 : 1.4} />
          ))}
        </svg>
      )}
    </AbsoluteFill>
  );
};
