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
