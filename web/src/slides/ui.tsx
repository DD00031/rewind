import { createContext, useContext } from "react";
import { AbsoluteFill, Easing, Img, interpolate, useCurrentFrame } from "remotion";
import { enter } from "../lib/anim";
import { useMedia } from "../lib/media";
import type { Theme } from "../themes";

/** True when a caption sits at the bottom of the slide, so pages leave room for it. */
export const CaptionSpace = createContext(false);

/** A slide's canvas: centred, one idea filling the screen. Lists inside stretch to the full width. */
export const Page: React.FC<{ theme: Theme; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, children, style }) => {
  const caption = useContext(CaptionSpace);
  return (
    <div style={{
      position: "absolute", inset: 0, padding: `170px 90px ${caption ? 300 : 170}px`, display: "flex", flexDirection: "column",
      alignItems: "center", justifyContent: "center", textAlign: "center",
      color: theme.fg, fontFamily: theme.fontBody, ...style,
    }}>{children}</div>
  );
};

/** Narration as subtitles: centred, no box, readable over any background. */
export const Caption: React.FC<{ theme: Theme; text: string }> = ({ theme, text }) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [22, 40], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{
      position: "absolute", left: 110, right: 110, bottom: 130, textAlign: "center",
      opacity: t, transform: `translateY(${(1 - t) * 16}px)`, fontFamily: theme.fontBody, color: theme.fg,
      fontSize: 38, lineHeight: 1.4, fontWeight: 500, textWrap: "balance",
      textShadow: theme.light ? "none" : "0 2px 18px rgba(0,0,0,.55)",
    }}>{text}</div>
  );
};

export const Kicker: React.FC<{ theme: Theme; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, children, style }) => (
  <div style={{ fontSize: 46, fontWeight: 700, color: theme.accent, letterSpacing: 0.2, textWrap: "balance", ...style }}>{children}</div>
);

/** Big type: Archivo at its widest and heaviest. */
export const Display: React.FC<{ theme: Theme; size?: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, size = 120, children, style }) => (
  <div style={{
    fontFamily: theme.fontDisplay, fontSize: size, fontWeight: 800, fontStretch: "125%", lineHeight: 1.0,
    letterSpacing: -size * 0.025, textWrap: "balance", ...style,
  }}>
    {children}
  </div>
);

/**
 * Font size for one line of display type so it fits `width` px: Archivo at full width runs about
 * 0.7 em per character (digits a little wider). Never above `max`.
 */
export function fitSize(text: string, max: number, width = 900, em = 0.7): number {
  return Math.floor(Math.min(max, width / Math.max(1, text.length * em)));
}

/** Body copy under a headline. */
export const Lede: React.FC<{ theme: Theme; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, children, style }) => (
  <div style={{ fontSize: 44, lineHeight: 1.4, fontWeight: 500, color: theme.fg, opacity: 0.9, textWrap: "balance", maxWidth: 880, ...style }}>{children}</div>
);

/** A highlighted word or number inside running text. */
export const Em: React.FC<{ theme: Theme; children: React.ReactNode }> = ({ theme, children }) => (
  <span style={{ color: theme.accent, fontWeight: 700 }}>{children}</span>
);

function initials(s: string) {
  return s.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

/** Album art, or a coloured tile with initials when there is none. */
export const Cover: React.FC<{ src?: string | null; label: string; size: number; theme: Theme; radius?: number; style?: React.CSSProperties; shadow?: boolean }> = ({ src, label, size, theme, radius = 12, style, shadow }) => {
  const media = useMedia();
  const url = media(src);
  const box: React.CSSProperties = {
    width: size, height: size, borderRadius: radius, flexShrink: 0, overflow: "hidden",
    boxShadow: shadow ? `0 ${size * 0.06}px ${size * 0.16}px rgba(0,0,0,${theme.light ? 0.25 : 0.55})` : undefined, ...style,
  };
  if (url) return <Img src={url} style={{ ...box, objectFit: "cover" }} />;
  return (
    <div style={{ ...box, background: `linear-gradient(150deg, ${theme.accent2}, ${theme.surface})`, color: theme.fg, display: "flex", alignItems: "center",
      justifyContent: "center", fontFamily: theme.fontDisplay, fontWeight: 800, fontStretch: "125%", fontSize: size * 0.3 }}>
      {initials(label)}
    </div>
  );
};

/** A cover blown up, blurred and darkened behind the slide, the way music apps frame a song. */
export const ArtBackdrop: React.FC<{ src?: string | null; theme: Theme; opacity?: number }> = ({ src, theme, opacity = 1 }) => {
  const media = useMedia();
  const url = media(src);
  if (!url) return null;
  return (
    <AbsoluteFill style={{ opacity, overflow: "hidden" }}>
      <Img src={url} style={{ position: "absolute", left: -300, top: -300, width: 1680, height: 2520, objectFit: "cover", filter: "blur(70px) saturate(1.4)", opacity: theme.light ? 0.5 : 0.75 }} />
      <AbsoluteFill style={{ background: theme.light
        ? `linear-gradient(180deg, ${theme.bg}55, ${theme.bg}cc 75%)`
        : `linear-gradient(180deg, ${theme.bg}66 0%, ${theme.bg}99 45%, ${theme.bg}ee 85%)` }} />
    </AbsoluteFill>
  );
};

export const clampText: React.CSSProperties = { whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" };

const easeInOut = Easing.bezier(0.45, 0, 0.2, 1);

/** Opacity for a part of a slide that's on screen from `a` to `b` (frames), with short fades; `b` = Infinity stays. */
export function phase(frame: number, a: number, b = Infinity, fade = 10): number {
  const inT = interpolate(frame, [a, a + fade], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: easeInOut });
  const outT = b === Infinity ? 1 : interpolate(frame, [b - fade, b], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: easeInOut });
  return Math.min(inT, outT);
}

/** Scale-in pop for hero elements. */
export function pop(frame: number, start: number, duration = 18, from = 0.86): React.CSSProperties {
  const t = interpolate(frame, [start, start + duration], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.2, 1.3, 0.3, 1) });
  const o = interpolate(frame, [start, start + duration * 0.5], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return { opacity: o, transform: `scale(${from + (1 - from) * t})` };
}

/**
 * The teaser before a reveal ("You listened to a lot this year." / "We kept a tally."), centred.
 * Visible from `a` to `b`.
 */
export const Teaser: React.FC<{ theme: Theme; title: React.ReactNode; sub?: React.ReactNode; a?: number; b: number }> = ({ theme, title, sub, a = 0, b }) => {
  const frame = useCurrentFrame();
  const o = phase(frame, a, b, 12);
  if (o <= 0) return null;
  return (
    <Page theme={theme} style={{ opacity: o }}>
      <Display theme={theme} size={92} style={{ ...enter(frame, a + 2, 18, 40), lineHeight: 1.08 }}>{title}</Display>
      {sub && <Lede theme={theme} style={{ ...enter(frame, a + 16, 16, 30), marginTop: 40, color: theme.accent, opacity: 1 }}>{sub}</Lede>}
    </Page>
  );
};

export interface RowItem {
  title: string;
  subtitle?: string;
  meta?: string;
  cover?: string | null;
  coverLabel?: string;
}

/** Ranked list with covers, entering one by one from `start`. Left-aligned inside the centred page. */
export const Rows: React.FC<{ theme: Theme; items: RowItem[]; start?: number; size?: number; ranks?: boolean; round?: boolean; enter: (f: number, s: number) => React.CSSProperties }> = ({ theme, items, start = 20, size = 150, ranks = true, round = false, enter }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: size > 140 ? 40 : 30, width: "100%", textAlign: "left" }}>
      {items.map((it, i) => (
        <div key={i} style={{ ...enter(frame, start + i * 10), display: "flex", alignItems: "center", gap: 34 }}>
          {ranks && <Display theme={theme} size={60} style={{ width: 80, textAlign: "center", color: i === 0 ? theme.accent : theme.muted }}>{i + 1}</Display>}
          <Cover src={it.cover} label={it.coverLabel ?? it.title} size={size} theme={theme} radius={round ? size / 2 : 12} shadow />
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ ...clampText, fontSize: 50, fontWeight: 700 }}>{it.title}</div>
            {it.subtitle && <div style={{ ...clampText, fontSize: 38, color: theme.muted, marginTop: 6 }}>{it.subtitle}</div>}
            {it.meta && <div style={{ ...clampText, fontSize: 32, color: theme.accent, marginTop: 6 }}>{it.meta}</div>}
          </div>
        </div>
      ))}
    </div>
  );
};

/** Colours for series (eras, origins): theme accents first, then the year's palette. */
export function seriesColors(theme: Theme, palette?: string[] | null): string[] {
  return [theme.accent, theme.accent2, ...(palette ?? []), "#8ab4f8", "#f28b82", "#fdd663", "#81c995"];
}
