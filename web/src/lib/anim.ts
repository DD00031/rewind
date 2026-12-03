import { Easing, interpolate } from "remotion";

const ease = Easing.bezier(0.2, 0.8, 0.2, 1);

/** Opacity + upward slide starting at `start` (frames). Driven only by the frame number. */
export function enter(frame: number, start: number, duration = 14, distance = 60): React.CSSProperties {
  const t = interpolate(frame, [start, start + duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: ease,
  });
  return { opacity: t, transform: `translateY(${(1 - t) * distance}px)` };
}

export function progress(frame: number, start: number, duration: number): number {
  return interpolate(frame, [start, start + duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: ease,
  });
}

export function countUp(frame: number, start: number, duration: number, value: number): number {
  return value * progress(frame, start, duration);
}
