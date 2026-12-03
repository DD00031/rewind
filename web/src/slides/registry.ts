import audioTwin from "./audio-twin";
import clockHeatmap from "./clock-heatmap";
import discoveries from "./discoveries";
import eras from "./eras";
import intro from "./intro";
import introTrack from "./intro-track";
import listeningAge from "./listening-age";
import lostAndFound from "./lost-and-found";
import minutes from "./minutes";
import moodEnergy from "./mood-energy";
import obscurePicks from "./obscure-picks";
import originSplit from "./origin-split";
import rideOrDie from "./ride-or-die";
import seasons from "./seasons";
import soundStatus from "./sound-status";
import streaks from "./streaks";
import summaryCard from "./summary-card";
import timeCapsule from "./time-capsule";
import topAlbums from "./top-albums";
import topArtists from "./top-artists";
import topGenres from "./top-genres";
import topSongJourney from "./top-song-journey";
import topSongQuiz from "./top-song-quiz";
import topTracks from "./top-tracks";
import tradingCards from "./trading-cards";
import type { SlideModule } from "./types";
import yearAsBook from "./year-as-book";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const SLIDES: Record<string, SlideModule<any>> = Object.fromEntries(
  [
    intro, introTrack, minutes, topGenres, topSongJourney, topTracks, topAlbums, listeningAge, discoveries, topArtists,
    soundStatus, audioTwin, timeCapsule, topSongQuiz, tradingCards, yearAsBook, eras, lostAndFound, rideOrDie,
    originSplit, clockHeatmap, seasons, streaks, obscurePicks, moodEnergy, summaryCard,
  ].map((m) => [m.id, m]),
);
