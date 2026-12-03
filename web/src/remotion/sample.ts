import type { Stats } from "../types/stats";

/** Tiny made-up stats so `pnpm studio` opens without real data. Real renders pass stats as props. */
const t = (track: string, artist: string, plays: number) => ({ track, artist, album: `${track} (LP)`, plays, minutes: plays * 3.5 });

export const SAMPLE_STATS: Stats = {
  meta: {
    label: "2026", year: 2026, range_from: "2026-01-01", range_to: "2026-12-31", timezone: "Europe/Amsterdam",
    generated_at: "2026-12-31T12:00:00Z", listens: 9000, duplicates_excluded: 120, estimated_duration_share: 0,
  },
  totals: {
    plays: 9000, minutes: 34000, unique_tracks: 900, unique_artists: 120, unique_albums: 300, days_with_music: 340,
    days_in_range: 365, top_day: { date: "2026-07-14", plays: 120, minutes: 410 },
  },
  tops: {
    tracks: [t("Paper Moons", "Quiet Orchard", 220), t("Static", "Neon Pilots", 190), t("Holiday", "Lunar Choir", 150),
      t("Bloom", "Quiet Orchard", 140), t("Drive", "Copper Atlas", 120)],
    artists: [{ artist: "Quiet Orchard", plays: 900, minutes: 3100 }, { artist: "Neon Pilots", plays: 700, minutes: 2500 },
      { artist: "Lunar Choir", plays: 500, minutes: 1800 }, { artist: "Copper Atlas", plays: 400, minutes: 1400 },
      { artist: "Glass Foxes", plays: 300, minutes: 1000 }],
    albums: [{ album: "Paper Moons", artist: "Quiet Orchard", plays: 400, minutes: 1400 },
      { album: "Static", artist: "Neon Pilots", plays: 300, minutes: 1000 },
      { album: "Holiday", artist: "Lunar Choir", plays: 200, minutes: 700 },
      { album: "Drive", artist: "Copper Atlas", plays: 150, minutes: 500 }],
    genres: [{ genre: "dream pop", plays: 2500, minutes: 9000 }, { genre: "synth-pop", plays: 1800, minutes: 6000 },
      { genre: "indie rock", plays: 1200, minutes: 4000 }],
  },
  discovery: {
    reliable: true, new_artists: 14, new_artist_share_of_artists: 0.12, new_artist_share_of_plays: 0.09,
    biggest: { artist: "Glass Foxes", plays: 300, minutes: 1000 }, top_new: [{ artist: "Glass Foxes", plays: 300, minutes: 1000 }],
  },
  palette: ["#2b1d3a", "#e9724c", "#7ad3c0"],
};
