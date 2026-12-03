import { createContext, useContext } from "react";
import { Img, interpolate, useCurrentFrame } from "remotion";
import { useMedia } from "../lib/media";
import type { Theme } from "../themes";

/** True when a caption sits at the bottom of the slide, so pages leave room for it. */
export const CaptionSpace = createContext(false);

export const Page: React.FC<{ theme: Theme; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, children, style }) => {
  const caption = useContext(CaptionSpace);
  return (
    <div style={{
      position: "absolute", inset: 0, padding: `150px 96px ${caption ? 300 : 120}px`, display: "flex", flexDirection: "column",
      color: theme.fg, fontFamily: theme.fontBody, ...style,
    }}>{children}</div>
  );
};

export const Caption: React.FC<{ theme: Theme; text: string }> = ({ theme, text }) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [22, 40], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{
      position: "absolute", left: 96, right: 96, bottom: 120, display: "flex", gap: 28, alignItems: "stretch",
      opacity: t, transform: `translateY(${(1 - t) * 20}px)`, fontFamily: theme.fontBody, color: theme.fg,
    }}>
      <div style={{ width: 6, borderRadius: 3, background: theme.accent, flexShrink: 0 }} />
      <div style={{ fontSize: 40, lineHeight: 1.35, fontWeight: 500 }}>{text}</div>
    </div>
  );
};

export const Kicker: React.FC<{ theme: Theme; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, children, style }) => (
  <div style={{ fontSize: 44, fontWeight: 600, color: theme.muted, letterSpacing: 1, ...style }}>{children}</div>
);

export const Display: React.FC<{ theme: Theme; size?: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, size = 120, children, style }) => (
  <div style={{ fontFamily: theme.fontDisplay, fontSize: size, fontWeight: 700, lineHeight: 1.0, letterSpacing: -size * 0.03, ...style }}>
    {children}
  </div>
);

function initials(s: string) {
  return s.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

/** Album art, or a coloured tile with initials when there is none. */
export const Cover: React.FC<{ src?: string | null; label: string; size: number; theme: Theme; radius?: number; style?: React.CSSProperties }> = ({ src, label, size, theme, radius = 12, style }) => {
  const media = useMedia();
  const url = media(src);
  const box: React.CSSProperties = { width: size, height: size, borderRadius: radius, flexShrink: 0, overflow: "hidden", ...style };
  if (url) return <Img src={url} style={{ ...box, objectFit: "cover" }} />;
  return (
    <div style={{ ...box, background: theme.surface, color: theme.accent, display: "flex", alignItems: "center",
      justifyContent: "center", fontFamily: theme.fontDisplay, fontWeight: 700, fontSize: size * 0.32 }}>
      {initials(label)}
    </div>
  );
};

export const clampText: React.CSSProperties = { whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" };

export interface RowItem {
  title: string;
  subtitle?: string;
  meta?: string;
  cover?: string | null;
  coverLabel?: string;
}

/** Ranked list with covers, entering one by one from `start`. */
export const Rows: React.FC<{ theme: Theme; items: RowItem[]; start?: number; size?: number; ranks?: boolean; round?: boolean; enter: (f: number, s: number) => React.CSSProperties }> = ({ theme, items, start = 20, size = 150, ranks = true, round = false, enter }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: size > 140 ? 40 : 30 }}>
      {items.map((it, i) => (
        <div key={i} style={{ ...enter(frame, start + i * 10), display: "flex", alignItems: "center", gap: 34 }}>
          {ranks && <Display theme={theme} size={64} style={{ width: 80, color: i === 0 ? theme.accent : theme.muted }}>{i + 1}</Display>}
          <Cover src={it.cover} label={it.coverLabel ?? it.title} size={size} theme={theme} radius={round ? size / 2 : 12} />
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ ...clampText, fontSize: 50, fontWeight: 700 }}>{it.title}</div>
            {it.subtitle && <div style={{ ...clampText, fontSize: 38, color: theme.muted, marginTop: 6 }}>{it.subtitle}</div>}
            {it.meta && <div style={{ ...clampText, fontSize: 32, color: theme.accent2, marginTop: 6 }}>{it.meta}</div>}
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
