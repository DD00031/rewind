const nf = new Intl.NumberFormat("en-US");

export const int = (n: number) => nf.format(Math.round(n));

export function longDate(iso: string): string {
  const d = new Date(iso + (iso.length === 10 ? "T12:00:00" : ""));
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "long" });
}

export function pct(x: number): string {
  return `${Math.round(x * 100)}%`;
}

export function titleCase(s: string): string {
  return s.replace(/\b\w/g, (c) => c.toUpperCase());
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/** "2026-03" -> "March" (or "Mar" when short). */
export function monthName(ym: string, short = false): string {
  const name = MONTHS[Number(ym.slice(5, 7)) - 1] ?? ym;
  return short ? name.slice(0, 3) : name;
}

/** "2026-01-03" .. "2026-03-28" -> "Jan – Mar" (adds years when they differ). */
export function dateRange(a: string, b: string): string {
  const fa = monthName(a.slice(0, 7), true), fb = monthName(b.slice(0, 7), true);
  if (a.slice(0, 4) !== b.slice(0, 4)) return `${fa} ${a.slice(0, 4)} – ${fb} ${b.slice(0, 4)}`;
  return fa === fb ? fa : `${fa} – ${fb}`;
}

export function clock(iso: string): string {
  return iso.slice(11, 16);
}

export function weekdayDate(iso: string): string {
  const d = new Date(iso.slice(0, 10) + "T12:00:00");
  return d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
}

/** Deterministic shuffle (same order in every render). */
export function seededShuffle<T>(xs: T[], seed: number): T[] {
  const a = [...xs];
  let s = seed || 1;
  for (let i = a.length - 1; i > 0; i--) {
    s = (s * 16807) % 2147483647;
    const j = s % (i + 1);
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
