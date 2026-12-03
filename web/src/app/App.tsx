import { Player, type PlayerRef } from "@remotion/player";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FPS } from "../remotion/Root";
import { Story, type StoryProps } from "../remotion/Story";
import { buildTimeline } from "../remotion/timeline";
import { SLIDES } from "../slides/registry";
import { resolveTheme, THEME_IDS } from "../themes";
import type { Stats } from "../types/stats";
import { loadIndex, loadPreset, loadStats, mediaBase, type Index, type Preset } from "./api";
import { Editor } from "./Editor";

export function App() {
  const [index, setIndex] = useState<Index | null>(null);
  const [label, setLabel] = useState<string | null>(null);
  const [presetName, setPresetName] = useState<string | null>(null);
  const [themeOverride, setThemeOverride] = useState<string>("");
  const [stats, setStats] = useState<Stats | null>(null);
  const [preset, setPreset] = useState<Preset | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(() => new URLSearchParams(location.search).has("edit"));
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    loadIndex().then((i) => {
      setIndex(i);
      setLabel((l) => l ?? i.default_label);
      setPresetName((p) => p ?? i.default_preset);
    }).catch((e) => setError(String(e)));
  }, [reload]);
  useEffect(() => { if (label) loadStats(label).then(setStats).catch((e) => setError(String(e))); }, [label]);
  useEffect(() => { if (presetName) loadPreset(presetName).then(setPreset).catch((e) => setError(String(e))); }, [presetName, reload]);

  if (error) return <div className="message">Could not load your Rewind: {error}</div>;
  if (index && !index.labels.length) return <div className="message">No stats yet. Run <code>rewind stats</code> first.</div>;
  if (!index || !stats || !preset || !label) return <div className="message">Loading…</div>;
  return (
    <StoryPlayer key={`${label}|${preset.name}|${themeOverride}`} stats={stats} preset={preset} label={label}
      theme={themeOverride || preset.theme} index={index}
      onLabel={setLabel} onPreset={setPresetName} onTheme={setThemeOverride} themeOverride={themeOverride}
      editing={editing} onEditing={setEditing}
      onEdit={(p) => { if (p.theme !== preset.theme) setThemeOverride(""); setPreset(p); setNotice(null); }}
      onSaved={(name, msg) => { setNotice(msg); setPresetName(name); setReload((r) => r + 1); }} notice={notice} />
  );
}

interface PlayerProps {
  stats: Stats; preset: Preset; label: string; theme: string; index: Index; themeOverride: string;
  onLabel: (l: string) => void; onPreset: (p: string) => void; onTheme: (t: string) => void;
  editing: boolean; onEditing: (e: boolean) => void; onEdit: (p: Preset) => void;
  onSaved: (name: string, message: string) => void; notice: string | null;
}

function StoryPlayer({ stats, preset, label, theme, index, themeOverride, onLabel, onPreset, onTheme, editing, onEditing, onEdit, onSaved, notice }: PlayerProps) {
  const player = useRef<PlayerRef>(null);
  // Quizzes are dropped from the web story too when the preset turns them off.
  const specs = useMemo(() => preset.slides.filter((sl) => preset.web.quizzes || !SLIDES[sl.id]?.Interactive), [preset]);
  const timeline = useMemo(() => buildTimeline(stats, specs, "web", {
    captions: preset.narration?.captions ?? "none", beatSync: preset.video?.beat_sync ?? false, musicBed: preset.video?.music_bed ?? true,
    voice: preset.narration?.voice ?? false,
  }), [stats, specs, preset]);
  const [answered, setAnswered] = useState<Set<number>>(new Set());
  const [frame, setFrame] = useState(0);
  const [started, setStarted] = useState(preset.web.autoplay);
  const [ended, setEnded] = useState(false);
  const [menu, setMenu] = useState(false);
  const holding = useRef<{ t: number; wasPlaying: boolean } | null>(null);

  const props: StoryProps = useMemo(() => ({
    stats, slides: specs, theme, mode: "web", audio: true, mediaBase: mediaBase(label), timeline: timeline.entries,
    segments: timeline.segments, beats: timeline.beats,
    captions: (preset.narration?.captions ?? "none"), targetSeconds: null,
  }), [stats, specs, preset, theme, label, timeline]);

  useEffect(() => {
    const p = player.current;
    if (!p) return;
    const onFrame = (e: { detail: { frame: number } }) => setFrame(e.detail.frame);
    const onEnded = () => setEnded(true);
    p.addEventListener("frameupdate", onFrame);
    p.addEventListener("ended", onEnded);
    return () => { p.removeEventListener("frameupdate", onFrame); p.removeEventListener("ended", onEnded); };
  }, []);

  const current = Math.max(0, timeline.entries.findIndex((e) => frame >= e.from && frame < e.from + e.durationInFrames));
  const entry = timeline.entries[current];
  const Interactive = entry ? SLIDES[entry.id]?.Interactive : undefined;
  const quizOpen = !!Interactive && started && !answered.has(current) && frame >= entry.from + 20;
  useEffect(() => { if (quizOpen) player.current?.pause(); }, [quizOpen]);
  const go = useCallback((i: number) => {
    const p = player.current;
    if (!p) return;
    const entries = timeline.entries;
    if (i >= entries.length) { p.seekTo(timeline.total - 1); p.pause(); setEnded(true); return; }
    p.seekTo(entries[Math.max(0, i)].from);
    setEnded(false);
    p.play();
  }, [timeline]);

  const start = () => { setStarted(true); setEnded(false); setAnswered(new Set()); player.current?.seekTo(0); player.current?.play(); };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && e.target.closest("input, select, textarea, .editor")) return;
      if (e.key === "ArrowRight") go(current + 1);
      else if (e.key === "ArrowLeft") go(current - 1);
      else if (e.key === " ") { e.preventDefault(); player.current?.toggle(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, current]);

  const down = () => {
    holding.current = { t: performance.now(), wasPlaying: !!player.current?.isPlaying() };
    setTimeout(() => { if (holding.current && performance.now() - holding.current.t >= 240) player.current?.pause(); }, 250);
  };
  const up = (dir: number) => {
    const h = holding.current;
    holding.current = null;
    if (!h) return;
    if (performance.now() - h.t >= 240) { if (h.wasPlaying) player.current?.play(); return; }
    const inSlide = frame - (timeline.entries[current]?.from ?? 0);
    go(dir < 0 && inSlide > FPS ? current : current + dir);
  };

  return (
    <div className={editing ? "stage editing" : "stage"}>
      <div className="frame">
        <Player ref={player} component={Story} inputProps={props} durationInFrames={Math.max(1, timeline.total)}
          compositionWidth={1080} compositionHeight={1920} fps={FPS} style={{ width: "100%", height: "100%" }}
          controls={false} clickToPlay={false} doubleClickToFullscreen={false} spaceKeyToPlayOrPause={false}
          acknowledgeRemotionLicense />
        <div className="bars">
          {timeline.entries.map((e, i) => (
            <div key={i} className="bar">
              <div style={{ width: `${Math.min(1, Math.max(0, (frame - e.from) / e.durationInFrames)) * 100}%` }} />
            </div>
          ))}
        </div>
        {quizOpen && Interactive && (
          <div className="interactive">
            <Interactive stats={stats} params={entry.params} theme={resolveTheme(theme, stats)} durationInFrames={entry.durationInFrames}
              onDone={() => { setAnswered((a) => new Set(a).add(current)); go(current + 1); }} />
          </div>
        )}
        {started && !ended && !quizOpen && (
          <div className="taps">
            <div onPointerDown={down} onPointerUp={() => up(-1)} onPointerLeave={() => (holding.current = null)} />
            <div onPointerDown={down} onPointerUp={() => up(1)} onPointerLeave={() => (holding.current = null)} />
          </div>
        )}
        {(!started || ended) && (
          <button className="cover" onClick={start}>
            <span className="big">{ended ? "Watch again" : `Your ${stats.meta.year ?? stats.meta.label}`}</span>
            <span>{ended ? "" : "Tap to start, sound on"}</span>
          </button>
        )}
        <button className="menu-btn" aria-label="Options" onClick={() => setMenu(!menu)}>⋯</button>
        {menu && (
          <div className="menu">
            <label>Year
              <select value={label} onChange={(e) => onLabel(e.target.value)}>
                {index.labels.map((l) => <option key={l}>{l}</option>)}
              </select>
            </label>
            <label>Preset
              <select value={preset.name} onChange={(e) => onPreset(e.target.value)}>
                {index.presets.map((p) => <option key={p}>{p}</option>)}
              </select>
            </label>
            <label>Theme
              <select value={themeOverride} onChange={(e) => onTheme(e.target.value)}>
                <option value="">Preset default ({preset.theme})</option>
                {THEME_IDS.map((t) => <option key={t}>{t}</option>)}
              </select>
            </label>
            <button className="edit-btn" onClick={() => { onEditing(!editing); setMenu(false); }}>{editing ? "Close editor" : "Edit preset…"}</button>
            {timeline.skipped.length > 0 && (
              <details>
                <summary>{timeline.skipped.length} slide(s) skipped</summary>
                <ul>{timeline.skipped.map((s) => <li key={s.id}><b>{s.id}</b>: {s.reason}</li>)}</ul>
              </details>
            )}
          </div>
        )}
      </div>
      {editing && (
        <Editor preset={preset} index={index} skipped={timeline.skipped} onChange={onEdit} onSaved={onSaved} onClose={() => onEditing(false)} notice={notice} />
      )}
    </div>
  );
}
