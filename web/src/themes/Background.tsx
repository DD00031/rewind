import { createContext, useContext, useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { mix, type Theme } from ".";
import { Beats, pulseAt } from "../lib/beats";

const RIPPLE_LAG = 1.4; // frames per ring: a beat travels outward through the contour lines
const RIPPLE_PX = 16;
const SCENE_FADE = 24; // frames the colours take to change at a slide change

/** Where each slide starts (absolute frames), so the background can change colour with the slides. */
export const SceneStarts = createContext<number[]>([]);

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

/** The scene colours at this frame: the current slide's, blended from the previous slide's as it starts. */
function sceneColors(theme: Theme, starts: number[], frame: number): string[] {
  const n = theme.scenes.length;
  let i = 0;
  while (i + 1 < starts.length && starts[i + 1] <= frame) i++;
  const cur = theme.scenes[i % n];
  const prev = theme.scenes[(i - 1 + n) % n];
  const t = i === 0 ? 1 : Math.min(1, (frame - starts[i]) / SCENE_FADE);
  const k = t * t * (3 - 2 * t);
  return [0, 1, 2].map((j) => mix(prev[j % prev.length], cur[j % cur.length], k));
}

/** Static noise tile, made once in the browser. */
let grainUrl: string | null = null;
function grainTile(): string | null {
  if (grainUrl || typeof document === "undefined") return grainUrl;
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const ctx = c.getContext("2d");
  if (!ctx) return null;
  const img = ctx.createImageData(256, 256);
  let s = 1234567;
  for (let i = 0; i < img.data.length; i += 4) {
    s = (s * 1103515245 + 12345) & 0x7fffffff;
    const v = s & 255;
    img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
    img.data[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  grainUrl = c.toDataURL("image/png");
  return grainUrl;
}

// Blob paths: centre (fractions of the frame), drift radius and speed, size.
const BLOBS = [
  // Colour sits at the top and bottom edges, the middle stays dark for the type.
  { x: 0.25, y: 0.02, rx: 0.22, ry: 0.03, sp: 0.011, ph: 0.0, r: 640, c: 0 },
  { x: 0.8, y: 0.08, rx: 0.15, ry: 0.04, sp: 0.009, ph: 2.1, r: 520, c: 1 },
  { x: 0.7, y: 0.98, rx: 0.22, ry: 0.03, sp: 0.013, ph: 4.0, r: 680, c: 1 },
  { x: 0.15, y: 0.92, rx: 0.12, ry: 0.04, sp: 0.008, ph: 1.2, r: 520, c: 0 },
  { x: 0.95, y: 0.55, rx: 0.04, ry: 0.12, sp: 0.006, ph: 3.3, r: 380, c: 2 },
];

export const Background: React.FC<{ theme: Theme; energy?: number }> = ({ theme, energy = 1 }) => {
  const frame = useCurrentFrame();
  const beats = useContext(Beats);
  const starts = useContext(SceneStarts);
  const t = frame * energy;
  // Sound-reactive: each beat pushes the rings outward one after another, so it reads as a wave from the centre.
  const push = (k: number) => RIPPLE_PX * pulseAt(beats, frame - k * RIPPLE_LAG, 12);
  const glow = pulseAt(beats, frame, 10);
  const colors = sceneColors(theme, starts, frame);
  const grain = useMemo(grainTile, []);
  const blend = theme.light ? "multiply" : "screen";
  return (
    <AbsoluteFill style={{ background: theme.bg, overflow: "hidden" }}>
      {theme.glow > 0 && BLOBS.map((b, i) => {
        const a = t * b.sp + b.ph;
        const cx = (b.x + b.rx * Math.sin(a)) * 1080;
        const cy = (b.y + b.ry * Math.cos(a * 1.3)) * 1920;
        const r = b.r * (1 + 0.06 * glow + 0.05 * Math.sin(a * 0.7));
        const c = colors[b.c % colors.length];
        const o = theme.glow * (b.c === 2 ? 0.45 : 0.9);
        return (
          <div key={i} style={{
            position: "absolute", left: cx - r, top: cy - r, width: r * 2, height: r * 2, borderRadius: "50%",
            background: `radial-gradient(circle at 50% 50%, ${c} 0%, ${c}cc 25%, ${c}55 50%, ${c}00 71%)`,
            opacity: o, mixBlendMode: blend,
          }} />
        );
      })}
      {theme.contours && (
        <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
          {[...rings(860, 380, 16, 1.3, t, push), ...rings(180, 1500, 18, 4.1, t, push)].map((d, i) => (
            <path key={i} d={d} fill="none" stroke={i % 5 === 0 ? theme.accent : theme.fg}
              strokeOpacity={(i % 5 === 0 ? 0.22 + 0.2 * glow : 0.07 + 0.05 * glow) * theme.contourStrength}
              strokeWidth={i % 5 === 0 ? 2.2 : 1.4} />
          ))}
        </svg>
      )}
      {/* Darken the middle a touch so text over bright glows stays readable. */}
      <AbsoluteFill style={{
        background: theme.light
          ? `radial-gradient(ellipse 70% 45% at 50% 50%, ${theme.bg}99, ${theme.bg}00 100%)`
          : `radial-gradient(ellipse 85% 42% at 50% 50%, ${theme.bg}e6 0%, ${theme.bg}99 55%, ${theme.bg}00 100%)`,
      }} />
      {grain && theme.grain > 0 && (
        <AbsoluteFill style={{
          backgroundImage: `url(${grain})`, backgroundSize: "256px 256px",
          backgroundPosition: `${(frame * 97) % 256}px ${(frame * 61) % 256}px`,
          opacity: theme.grain, mixBlendMode: "overlay",
        }} />
      )}
    </AbsoluteFill>
  );
};
