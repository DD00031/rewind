import { createContext, useContext } from "react";
import { staticFile } from "remotion";

/** Base URL for media paths in stats.json. null = Remotion render, where media lives in the public dir. */
export const MediaBase = createContext<string | null>(null);

export function useMedia(): (path?: string | null) => string | null {
  const base = useContext(MediaBase);
  return (path) => (path ? (base !== null ? base + path : staticFile(path)) : null);
}
