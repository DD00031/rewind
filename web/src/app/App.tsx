import { Player, type PlayerRef } from "@remotion/player";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FPS } from "../remotion/Root";
import { HOLD_BEFORE_END, Story, type StoryProps } from "../remotion/Story";
import { buildTimeline, VOICE_LEAD } from "../remotion/timeline";
import { SLIDES } from "../slides/registry";
import { resolveTheme, THEME_IDS } from "../themes";
import type { Stats } from "../types/stats";
import { loadIndex, loadPreset, loadStats, mediaBase, type Index, type Preset } from "./api";
import { Editor } from "./Editor";
import { useStoryMusic } from "./music";
import { canShareFiles, saveOrShare, ShareCard } from "./ShareCard";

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
  // "tap" (default): each slide animates, then waits for the viewer; music keeps playing meanwhile.
  // "auto": plays straight through like the video.
  const tapMode = (preset.web.advance ?? "tap") === "tap";
  // Quizzes are dropped from the web story too when the preset turns them off.
  const specs = useMemo(() => preset.slides.filter((sl) => preset.web.quizzes || !SLIDES[sl.id]?.Interactive), [preset]);
  const timeline = useMemo(() => buildTimeline(stats, specs, "web", {
    captions: preset.narration?.captions ?? "none", beatSync: preset.video?.beat_sync ?? false, musicBed: preset.video?.music_bed ?? true,
    voice: preset.narration?.voice ?? false,
  }), [stats, specs, preset]);
  const entries = timeline.entries;
  const holdAt = useCallback((i: number) => {
    const e = entries[i];
    return e.from + Math.max(1, e.durationInFrames - HOLD_BEFORE_END);
  }, [entries]);
  const base = mediaBase(label);
  const music = useStoryMusic(stats, timeline, base, tapMode);

  const [answered, setAnswered] = useState<Set<number>>(new Set());
  const [frame, setFrame] = useState(0);
  const [started, setStarted] = useState(preset.web.autoplay);
  const [atEnd, setAtEnd] = useState(false);
  const [menu, setMenu] = useState(false);
  const [saving, setSaving] = useState<null | "save" | "share">(null);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const holding = useRef<{ t: number; wasPlaying: boolean } | null>(null);
  // The slide the viewer is on. Frame events can skip ahead when the browser is busy, so holds are
  // decided by this, not by whichever slide the frame happens to fall in.
  const active = useRef(0);

  const props: StoryProps = useMemo(() => ({
    stats, slides: specs, theme, mode: "web", audio: true, mediaBase: base, timeline: entries,
    // In tap mode the music is played by useStoryMusic, so it can outlast a slide; narration stays in the player.
    segments: tapMode ? [] : timeline.segments, beats: timeline.beats,
    captions: (preset.narration?.captions ?? "none"), targetSeconds: null,
  }), [stats, specs, preset, theme, base, timeline, entries, tapMode]);

  const current = tapMode ? Math.min(active.current, entries.length - 1)
    : Math.max(0, entries.findIndex((e) => frame >= e.from && frame < e.from + e.durationInFrames));
  const last = entries.length - 1;

  useEffect(() => {
    const p = player.current;
    if (!p) return;
    const onFrame = (e: { detail: { frame: number } }) => {
      const f = e.detail.frame;
      setFrame(f);
      if (!tapMode) active.current = Math.max(0, entries.findIndex((x) => f >= x.from && f < x.from + x.durationInFrames));
      const i = active.current;
      const v = entries[i]?.voice;
      music.setDuck(!!v && f >= entries[i].from + VOICE_LEAD && f < entries[i].from + VOICE_LEAD + v.durationInFrames + 6);
      // Hold on the slide's last full frame: always in tap mode, and on the final slide in auto mode.
      if ((tapMode || i === last) && entries[i] && f >= holdAt(i)) {
        p.pause();
        if (f !== holdAt(i)) { p.seekTo(holdAt(i)); setFrame(holdAt(i)); }
        if (i === last) setAtEnd(true);
      }
    };
    p.addEventListener("frameupdate", onFrame);
    return () => p.removeEventListener("frameupdate", onFrame);
  }, [entries, holdAt, tapMode, last, music]);

  const entry = entries[current];
  const Interactive = entry ? SLIDES[entry.id]?.Interactive : undefined;
  const quizOpen = !!Interactive && started && !answered.has(current) && frame >= entry.from + 20;
  useEffect(() => { if (quizOpen) player.current?.pause(); }, [quizOpen]);

  const go = useCallback((i: number) => {
    const p = player.current;
    if (!p) return;
    if (i > last) { p.pause(); p.seekTo(holdAt(last)); setFrame(holdAt(last)); active.current = last; setAtEnd(true); return; }
    const to = Math.max(0, i);
    active.current = to;
    setAtEnd(false);
    setSaveMsg(null);
    p.seekTo(entries[to].from);
    setFrame(entries[to].from);
    p.play();
    music.enter(to);
  }, [entries, holdAt, last, music]);

  const start = () => {
    setStarted(true);
    setAtEnd(false);
    setSaveMsg(null);
    setAnswered(new Set());
    music.stop();
    active.current = 0;
    player.current?.seekTo(0);
    player.current?.play();
    music.enter(0);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && e.target.closest("input, select, textarea, .editor")) return;
      const at = tapMode ? active.current : current; // live index: key repeats outrun re-renders
      if (e.key === "ArrowRight") go(at + 1);
      else if (e.key === "ArrowLeft") go(at - 1);
      else if (e.key === " ") {
        e.preventDefault();
        const p = player.current;
        if (!p) return;
        if (p.isPlaying()) { p.pause(); music.pause(); } else { if (frame < holdAt(current)) p.play(); music.resume(); }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, current, frame, holdAt, music, tapMode]);

  // Hold to pause (animation and music), as in other story players.
  const down = () => {
    holding.current = { t: performance.now(), wasPlaying: !!player.current?.isPlaying() };
    setTimeout(() => {
      if (holding.current && performance.now() - holding.current.t >= 240) { player.current?.pause(); music.pause(); }
    }, 250);
  };
  const up = (dir: number) => {
    const h = holding.current;
    holding.current = null;
    if (!h) return;
    if (performance.now() - h.t >= 240) { if (h.wasPlaying) player.current?.play(); music.resume(); return; }
    const at = tapMode ? active.current : current;
    const inSlide = frame - (entries[at]?.from ?? 0);
    go(dir < 0 && inSlide > FPS ? at : at + dir);
  };

  const year = String(stats.meta.year ?? stats.meta.label);
  const saveCard = (mode: "save" | "share") => { setSaveMsg(null); setSaving(mode); };
  const onCard = useCallback(async (png: Blob) => {
    const mode = saving;
    setSaving(null);
    const r = await saveOrShare(png, `rewind-${year}.png`, mode === "share");
    setSaveMsg(r === "saved" ? "Saved to your downloads." : r === "shared" ? "Shared." : null);
  }, [saving, year]);
  const onCardError = useCallback((e: unknown) => { setSaving(null); setSaveMsg(`Couldn't make the image: ${String(e)}`); }, []);
  const shareable = useMemo(canShareFiles, []);
  const endSpec = specs.find((s) => s.id === entries[last]?.id);

  return (
    <div className={editing ? "stage editing" : "stage"}>
      <div className="frame">
        <Player ref={player} component={Story} inputProps={props} durationInFrames={Math.max(1, timeline.total)}
          compositionWidth={1080} compositionHeight={1920} fps={FPS} style={{ width: "100%", height: "100%" }}
          controls={false} clickToPlay={false} doubleClickToFullscreen={false} spaceKeyToPlayOrPause={false}
          acknowledgeRemotionLicense />
        <div className="bars">
          {entries.map((e, i) => (
            <div key={i} className="bar">
              <div style={{ width: `${Math.min(1, Math.max(0, (frame - e.from) / (holdAt(i) - e.from))) * 100}%` }} />
            </div>
          ))}
        </div>
        {quizOpen && Interactive && (
          <div className="interactive">
            <Interactive stats={stats} params={entry.params} theme={resolveTheme(theme, stats)} durationInFrames={entry.durationInFrames}
              onDone={() => { setAnswered((a) => new Set(a).add(current)); go(current + 1); }} />
          </div>
        )}
        {started && !quizOpen && (
          <div className="taps">
            <div onPointerDown={down} onPointerUp={() => up(-1)} onPointerLeave={() => (holding.current = null)} />
            <div onPointerDown={down} onPointerUp={() => up(1)} onPointerLeave={() => (holding.current = null)} />
          </div>
        )}
        {started && atEnd && (
          <div className="end-actions">
            <button onClick={start}>↺ Watch again</button>
            {endSpec && <button onClick={() => saveCard("save")} disabled={!!saving}>{saving === "save" ? "Making image…" : "⤓ Save card"}</button>}
            {endSpec && shareable && <button onClick={() => saveCard("share")} disabled={!!saving}>{saving === "share" ? "Making image…" : "Share"}</button>}
            {saveMsg && <p role="status">{saveMsg}</p>}
          </div>
        )}
        {saving && endSpec && <ShareCard stats={stats} spec={endSpec} theme={theme} base={base} onReady={onCard} onError={onCardError} />}
        {!started && (
          <button className="cover" onClick={start}>
            <span className="big">Your {year}</span>
            <span>Tap to start, sound on</span>
            {tapMode && <span className="hint">Tap the right side for the next slide, the left to go back, hold to pause.</span>}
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
