/* Generated from schema/stats.schema.json by json-schema-to-typescript. Do not edit; run pnpm gen:types. */

export interface Stats {
  meta: Meta;
  totals?: Totals | null;
  tops?: Tops | null;
  firsts?: Firsts | null;
  journey?: Journey | null;
  habits?: Habits | null;
  loyalty?: Loyalty | null;
  discovery?: Discovery | null;
  listening_age?: ListeningAge | null;
  origin_split?: OriginSplit | null;
  seasons?: Seasons | null;
  time_capsule?: TimeCapsule | null;
  sound_status?: SoundStatus | null;
  eras?: Era[] | null;
  book?: Book | null;
  audio_twin?: AudioTwin | null;
  obscure_picks?: ObscurePick[] | null;
  mood_energy?: MoodEnergy | null;
  ai?: AIResults | null;
  palette?: string[] | null;
  clips?: {
    [k: string]: ClipInfo;
  };
  skipped?: {
    [k: string]: string;
  };
  warnings?: string[];
}
export interface Meta {
  schema_version?: number;
  label: string;
  year?: number | null;
  range_from: string;
  range_to: string;
  timezone: string;
  generated_at: string;
  history_from?: string | null;
  listens: number;
  duplicates_excluded: number;
  estimated_duration_share: number;
}
export interface Totals {
  plays: number;
  minutes: number;
  unique_tracks: number;
  unique_artists: number;
  unique_albums: number;
  days_with_music: number;
  days_in_range: number;
  top_day?: DayStat | null;
}
export interface DayStat {
  date: string;
  plays: number;
  minutes: number;
}
export interface Tops {
  tracks: TrackRef[];
  artists: ArtistRef[];
  albums: AlbumRef[];
  genres?: GenreRef[] | null;
  genre_count?: number | null;
}
export interface TrackRef {
  track: string;
  artist: string;
  album?: string | null;
  recording_mbid?: string | null;
  release_mbid?: string | null;
  plays: number;
  minutes: number;
  cover?: string | null;
  palette?: string[] | null;
  clip?: string | null;
}
export interface ArtistRef {
  artist: string;
  plays: number;
  minutes: number;
  cover?: string | null;
  image?: string | null;
  palette?: string[] | null;
}
export interface AlbumRef {
  album: string;
  artist: string;
  release_mbid?: string | null;
  plays: number;
  minutes: number;
  cover?: string | null;
  palette?: string[] | null;
}
export interface GenreRef {
  genre: string;
  plays: number;
  minutes: number;
}
export interface Firsts {
  first_listen?: TimedTrack | null;
  top_track_first_listen?: TimedTrack | null;
}
export interface TimedTrack {
  track: TrackRef;
  at: string;
}
export interface Journey {
  months: string[];
  top_track?: TrackRef | null;
  top_track_plays: number[];
  top_artists: Series[];
}
export interface Series {
  label: string;
  values: number[];
}
export interface Habits {
  heatmap: number[][];
  peak_hour: number;
  peak_weekday: number;
  chronotype: "night_owl" | "early_bird" | "daytime" | "evening";
  night_share: number;
  morning_share: number;
  weekday_avg_plays: number;
  weekend_avg_plays: number;
  longest_session?: Session | null;
}
export interface Session {
  start: string;
  end: string;
  plays: number;
  minutes: number;
}
export interface Loyalty {
  repeat_ratio: number;
  top5_artist_share: number;
  album_completion?: number | null;
  artist_streaks: Streak[];
}
export interface Streak {
  artist: string;
  days: number;
  start: string;
  end: string;
}
export interface Discovery {
  reliable: boolean;
  new_artists: number;
  new_artist_share_of_artists: number;
  new_artist_share_of_plays: number;
  biggest?: ArtistRef | null;
  top_new: ArtistRef[];
}
export interface ListeningAge {
  weighted_release_year: number;
  age: number;
  top_decade: string;
  decades: DecadeShare[];
  coverage: number;
}
export interface DecadeShare {
  decade: string;
  plays: number;
  share: number;
}
export interface OriginSplit {
  totals: {
    [k: string]: number;
  };
  months: OriginMonth[];
}
export interface OriginMonth {
  month: string;
  spotify: number;
  navidrome: number;
  other: number;
}
export interface Seasons {
  seasons: PeriodTop[];
  months: PeriodTop[];
}
export interface PeriodTop {
  period: string;
  plays: number;
  track?: TrackRef | null;
  artist?: ArtistRef | null;
}
export interface TimeCapsule {
  from_year: number;
  season_tops: PeriodTop[];
  quarter_tops?: PeriodTop[];
  years: YearTops[];
  lost_and_found: LostTrack[];
  ride_or_die_tracks: TrackRef[];
  ride_or_die_artists: ArtistRef[];
  then?: YearTops | null;
  now?: YearTops | null;
}
export interface YearTops {
  year: number;
  plays: number;
  tracks: TrackRef[];
  artists: ArtistRef[];
}
export interface LostTrack {
  track: TrackRef;
  last_played: string;
}
export interface SoundStatus {
  status: "explorer" | "devotee" | "night_owl" | "early_bird" | "marathoner" | "shapeshifter";
  title: string;
  text: string;
  scores: {
    [k: string]: number;
  };
}
export interface Era {
  name: string;
  name_source?: "template" | "llm";
  start: string;
  end: string;
  plays: number;
  genre?: string | null;
  artists: string[];
  track?: TrackRef | null;
}
export interface Book {
  title: string;
  subtitle: string;
  chapters: string[];
  source?: "template" | "llm";
}
export interface AudioTwin {
  user_name: string;
  similarity: number;
  top_track?: TwinTrack | null;
  shared_artists: string[];
}
export interface TwinTrack {
  track: string;
  artist: string;
  plays: number;
}
export interface ObscurePick {
  track: TrackRef;
  listeners: number;
  global_plays: number;
}
export interface MoodEnergy {
  engine: string;
  months: MoodMonth[];
  energy: number;
  valence: number;
  bpm: number;
  coverage: number;
  peak_energy_month: string;
  calmest_month: string;
  happiest_month: string;
  most_energetic?: TrackRef | null;
  calmest?: TrackRef | null;
}
export interface MoodMonth {
  month: string;
  energy: number;
  valence: number;
  bpm: number;
  coverage: number;
}
/**
 * What `rewind ai` added. Only present when it ran for these exact stats.
 */
export interface AIResults {
  model?: string | null;
  captions?: {
    [k: string]: string;
  };
  voice?: {
    [k: string]: Voice;
  };
  art?: {
    [k: string]: string;
  };
  art_engine?: string | null;
}
export interface Voice {
  src: string;
  duration: number;
  text: string;
}
/**
 * Beat grid of one audio clip, keyed in Stats.clips by its media path.
 */
export interface ClipInfo {
  bpm: number;
  beats: number[];
  duration: number;
}
