import type { FC } from "react";
import type { z } from "zod";
import type { Theme } from "../themes";
import type { Stats } from "../types/stats";

export type StatKey = Exclude<keyof Stats, "meta" | "skipped" | "warnings" | "palette">;

export interface ClipRef {
  src: string; // path relative to the stats.json folder
  startFrom?: number; // frames into the clip
}

export interface SlideProps<P> {
  stats: Stats;
  params: P;
  theme: Theme;
  durationInFrames: number;
}

export interface SlideModule<P = {}> {
  id: string;
  title: string;
  requires: StatKey[]; // skipped automatically if missing
  /** Extra data check beyond `requires` (e.g. discovery must be reliable). */
  available?: (stats: Stats, p: P) => boolean;
  params: z.ZodType<P>;
  defaultParams: P;
  durationInFrames: (stats: Stats, p: P) => number;
  /**
   * For slides told in parts (teaser, countdown, reveal): the shortest the slide may get when a target
   * length or beat sync trims it, so the last part still lands. Default: 60% of the natural length.
   */
  minDurationInFrames?: (stats: Stats, p: P) => number;
  videoSafe: boolean; // false = web only (e.g. quizzes)
  audio?: (stats: Stats, p: P) => ClipRef | null;
  /** Template caption (the narrator line). Shown when the preset's narration.captions isn't "none". */
  caption?: (stats: Stats, p: P) => string | null;
  Component: FC<SlideProps<P>>;
  /** Web only: an overlay the viewer interacts with; the player pauses until onDone. */
  Interactive?: FC<SlideProps<P> & { onDone: () => void }>;
}

export type CaptionMode = "none" | "template" | "llm";

export const defineSlide = <P,>(m: SlideModule<P>) => m;
