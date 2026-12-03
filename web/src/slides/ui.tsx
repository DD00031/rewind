import { Img } from "remotion";
import { useMedia } from "../lib/media";
import type { Theme } from "../themes";

export const Page: React.FC<{ theme: Theme; children: React.ReactNode; style?: React.CSSProperties }> = ({ theme, children, style }) => (
  <div style={{
    position: "absolute", inset: 0, padding: "150px 96px 120px", display: "flex", flexDirection: "column",
    color: theme.fg, fontFamily: theme.fontBody, ...style,
  }}>{children}</div>
);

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
