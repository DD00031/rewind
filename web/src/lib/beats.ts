import { createContext, useContext } from "react";
import { useCurrentFrame } from "remotion";

/** Absolute frames of the beats under the story. */
export const Beats = createContext<number[]>([]);

/** 1 on a beat, decaying to 0 over ~`frames` frames. For subtle beat-driven motion. */
export function useBeatPulse(frames = 8): number {
  return pulseAt(useContext(Beats), useCurrentFrame(), frames);
}

/** The beat pulse at any frame (e.g. a little in the past, for ripples). */
export function pulseAt(beats: number[], frame: number, frames = 8): number {
  let lo = 0;
  let hi = beats.length - 1;
  let last = -1;
  while (lo <= hi) { // last beat at or before this frame
    const mid = (lo + hi) >> 1;
    if (beats[mid] <= frame) { last = beats[mid]; lo = mid + 1; } else hi = mid - 1;
  }
  return last < 0 ? 0 : Math.exp(-(frame - last) / (frames / 3));
}
