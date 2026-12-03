// Render the story to MP4 (and optionally one PNG per slide). Called by `rewind render`.
// Usage: node scripts/render.mjs --props props.json --public-dir out/2026 --out video.mp4 [--stills dir] [--codec h264]
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import { readFileSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]]] : acc), []),
);
const here = path.dirname(fileURLToPath(import.meta.url));
const inputProps = JSON.parse(readFileSync(args.props, "utf8"));

const log = (m) => process.stdout.write(m + "\n");
log("bundling…");
const serveUrl = await bundle({ entryPoint: path.join(here, "../src/remotion/index.ts"), publicDir: path.resolve(args["public-dir"]) });
const composition = await selectComposition({ serveUrl, id: "Rewind", inputProps, logLevel: process.env.REWIND_RENDER_LOG ?? "info" });
for (const s of composition.props.skipped ?? []) log(`skipped slide ${s.id}: ${s.reason}`);
log(`rendering ${composition.durationInFrames} frames (${(composition.durationInFrames / composition.fps).toFixed(1)} s)…`);

let last = -1;
await renderMedia({
  composition, serveUrl, inputProps, codec: args.codec ?? "h264", outputLocation: args.out,
  hardwareAcceleration: process.platform === "darwin" ? "if-possible" : "disable",
  // Sized for sharing: plenty for 1080x1920 motion graphics, well under social upload limits.
  videoBitrate: args["video-bitrate"] ?? "6M", audioBitrate: "192k",
  logLevel: process.env.REWIND_RENDER_LOG ?? "info", concurrency: args.concurrency ? Number(args.concurrency) : null,
  // Shared-memory frame capture is a speed-up that works on macOS but crashed FFmpeg on Linux CI
  // ("FFmpeg closed its Remotion shared-memory ACK pipe"), so it stays off elsewhere.
  disableSharedMemoryCapture: process.platform !== "darwin",
  onProgress: ({ progress }) => {
    const p = Math.floor(progress * 20);
    if (p !== last) { last = p; log(`progress ${Math.round(progress * 100)}%`); }
  },
});
log(`wrote ${args.out}`);

if (args.stills) {
  mkdirSync(args.stills, { recursive: true });
  // Only this render's slides: old numbered PNGs would otherwise linger when the slide list changes.
  for (const f of readdirSync(args.stills)) if (/^\d+-[\w-]+\.png$/.test(f)) rmSync(path.join(args.stills, f));
  for (const [i, e] of composition.props.timeline.entries()) {
    const out = path.join(args.stills, `${String(i + 1).padStart(2, "0")}-${e.id}.png`);
    await renderStill({ composition, serveUrl, inputProps, output: out, frame: e.from + e.durationInFrames - 15, imageFormat: "png" });
    log(`wrote ${out}`);
  }
}
