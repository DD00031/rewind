// Print the template caption of every slide in a preset, as JSON {slideId: caption}.
// `rewind ai` gives these to the local LLM to rewrite. Usage: node captions.mjs --props props.json
import { build } from "esbuild";
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]]] : acc), []),
);
const here = path.dirname(fileURLToPath(import.meta.url));
const { stats, slides } = JSON.parse(readFileSync(args.props, "utf8"));

const dir = mkdtempSync(path.join(tmpdir(), "rewind-captions-"));
const file = path.join(dir, "timeline.mjs");
try {
  const out = await build({
    entryPoints: [path.join(here, "../src/remotion/timeline.ts")], bundle: true, platform: "node", format: "esm",
    write: false, jsx: "automatic", logLevel: "error",
    loader: { ".css": "empty", ".woff": "empty", ".woff2": "empty", ".png": "empty", ".svg": "empty" },
  });
  writeFileSync(file, out.outputFiles[0].contents);
  const { buildTimeline } = await import(pathToFileURL(file).href);
  const t = buildTimeline(stats, slides, "web", { captions: "template", audio: false });
  const captions = Object.fromEntries(t.entries.filter((e) => e.caption).map((e) => [e.id, e.caption]));
  process.stdout.write(JSON.stringify(captions));
} finally {
  rmSync(dir, { recursive: true, force: true });
}
