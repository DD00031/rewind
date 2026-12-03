import discoveries from "./discoveries";
import intro from "./intro";
import minutes from "./minutes";
import summaryCard from "./summary-card";
import topAlbums from "./top-albums";
import topArtists from "./top-artists";
import topGenres from "./top-genres";
import topTracks from "./top-tracks";
import type { SlideModule } from "./types";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const SLIDES: Record<string, SlideModule<any>> = Object.fromEntries(
  [intro, minutes, topTracks, topArtists, topAlbums, topGenres, discoveries, summaryCard].map((m) => [m.id, m]),
);
