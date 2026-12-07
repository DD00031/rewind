// Download Remotion's headless Chrome now (once, ~150 MB) instead of during the first render.
// Called by `rewind setup` and before each render. If Remotion's own download fails (some connections
// get reset partway), the last line is `REWIND_BROWSER_FALLBACK {json}` so Python can fetch the same
// file with resume.
import { ensureBrowser } from "@remotion/renderer";
import os from "node:os";

let last = -1;
let failed = false;

function fallback(err) {
  if (failed) return;
  failed = true;
  const url = String(err?.message ?? err).match(/https:\/\/\S+?\.zip(\?clear)?/)?.[0];
  if (!url) {
    process.stderr.write(`${err?.stack ?? err}\n`);
    process.exit(1);
  }
  const platform = os.platform() === "darwin" ? (os.arch() === "arm64" ? "mac-arm64" : "mac-x64")
    : os.platform() === "win32" ? "win64" : os.arch() === "arm64" ? "linux-arm64" : "linux64";
  const tested = url.match(/(\d+\.\d+\.\d+\.\d+)/)?.[1];
  const version = url.startsWith("https://remotion.media/") ? `${tested}-remotion-v3` : tested;
  process.stdout.write(`REWIND_BROWSER_FALLBACK ${JSON.stringify({ url, platform, version, error: String(err?.message ?? err).split("\n")[0] })}\n`);
  process.exit(3);
}

// Remotion also rejects an internal promise nobody awaits, which would crash Node before our catch runs.
process.on("unhandledRejection", fallback);
process.on("uncaughtException", fallback);

try {
  await ensureBrowser({
    onBrowserDownload: () => {
      return {
        version: null,
        onProgress: ({ percent }) => {
          if (last < 0) process.stdout.write("downloading the headless browser for rendering (once)…\n");
          const p = Math.floor(percent * 10);
          if (p !== last) { last = p; process.stdout.write(`browser ${Math.round(percent * 100)}%\n`); }
        },
      };
    },
  });
  process.stdout.write("headless browser ready\n");
} catch (err) {
  fallback(err);
}
