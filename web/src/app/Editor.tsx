import { useState } from "react";
import type { SlideSpec } from "../remotion/timeline";
import { SLIDES } from "../slides/registry";
import type { CaptionMode } from "../slides/types";
import { THEME_IDS } from "../themes";
import { deletePreset, presetYaml, savePreset, type Index, type Preset } from "./api";

interface Props {
  preset: Preset;
  index: Index;
  skipped: { id: string; reason: string }[];
  onChange: (p: Preset) => void;
  onSaved: (name: string, message: string) => void;
  onClose: () => void;
  /** A message that outlives a remount (the player restarts when the preset's name changes). */
  notice?: string | null;
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Edits the preset live (the player re-times as you go); saves to ~/.config/rewind/presets or downloads YAML. */
export function Editor({ preset, index, skipped, onChange, onSaved, onClose, notice }: Props) {
  const [name, setName] = useState(preset.name);
  const [open, setOpen] = useState<string | null>(null);
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(notice ? { ok: true, text: notice } : null);
  const [busy, setBusy] = useState(false);

  const enabled = preset.slides.map((s) => s.id);
  const disabled = Object.keys(SLIDES).filter((id) => !enabled.includes(id)).sort((a, b) => SLIDES[a].title.localeCompare(SLIDES[b].title));
  const skippedWhy = Object.fromEntries(skipped.map((s) => [s.id, s.reason]));

  const set = (patch: Partial<Preset>) => { setStatus(null); onChange({ ...preset, ...patch }); };
  const setSlides = (slides: SlideSpec[]) => set({ slides });
  const move = (i: number, d: number) => {
    const s = [...preset.slides];
    const j = i + d;
    if (j < 0 || j >= s.length) return;
    [s[i], s[j]] = [s[j], s[i]];
    setSlides(s);
  };
  const toggle = (id: string) => {
    if (enabled.includes(id)) return setSlides(preset.slides.filter((s) => s.id !== id));
    const s = [...preset.slides];
    const at = enabled.indexOf("summary-card");
    s.splice(at < 0 ? s.length : at, 0, { id, params: {} }); // new slides go before the closing card
    setSlides(s);
  };
  const setParam = (id: string, key: string, value: unknown) => {
    const def = (SLIDES[id].defaultParams ?? {}) as Record<string, unknown>;
    setSlides(preset.slides.map((s) => {
      if (s.id !== id) return s;
      const params = { ...(s.params ?? {}) };
      if (same(value, def[key])) delete params[key]; else params[key] = value;
      return { ...s, params };
    }));
  };

  const nameOk = /^[a-z0-9][a-z0-9_-]{0,47}$/.test(name);
  const builtinName = index.presets.includes(name) && !index.user_presets?.includes(name);
  const save = async () => {
    setBusy(true);
    try {
      await savePreset(name, preset);
      const text = `Saved to ~/.config/rewind/presets/${name}.yaml`;
      setStatus({ ok: true, text });
      onSaved(name, text);
    } catch (e) {
      setStatus({ ok: false, text: String(e instanceof Error ? e.message : e) });
    } finally { setBusy(false); }
  };
  const remove = async () => {
    if (!window.confirm(`Delete your preset “${name}”?`)) return;
    setBusy(true);
    try {
      const r = await deletePreset(name);
      const text = r.still_known ? `Deleted; the built-in “${name}” is back.` : `Deleted “${name}”.`;
      setStatus({ ok: true, text });
      onSaved(r.still_known ? name : index.default_preset, text);
    } catch (e) {
      setStatus({ ok: false, text: String(e instanceof Error ? e.message : e) });
    } finally { setBusy(false); }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([presetYaml(name, preset)], { type: "text/yaml" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${name}.yaml` });
    a.click();
    URL.revokeObjectURL(url);
  };

  const v = preset.video ?? {};
  const n = preset.narration ?? { captions: "none" as CaptionMode, voice: false };

  return (
    <aside className="editor" aria-label="Preset editor">
      <header>
        <h2>Edit preset</h2>
        <button className="ghost" onClick={onClose} aria-label="Close editor">✕</button>
      </header>

      <section>
        <label>Theme
          <select value={preset.theme} onChange={(e) => set({ theme: e.target.value })}>
            {THEME_IDS.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
      </section>

      <section>
        <h3>Slides <small>{enabled.length} on</small></h3>
        <ol className="slides">
          {preset.slides.map((s, i) => {
            const mod = SLIDES[s.id];
            const parsed = mod?.params.safeParse({ ...mod.defaultParams, ...(s.params ?? {}) });
            const values = (parsed?.success ? parsed.data : { ...mod?.defaultParams, ...s.params }) as Record<string, unknown>;
            const hasParams = mod && Object.keys(mod.defaultParams ?? {}).length > 0;
            return (
              <li key={s.id} className={skippedWhy[s.id] ? "skipped" : ""}>
                <div className="row">
                  <input type="checkbox" checked onChange={() => toggle(s.id)} aria-label={`Turn off ${mod?.title ?? s.id}`} />
                  <button className="title" onClick={() => setOpen(open === s.id ? null : s.id)} disabled={!hasParams}>
                    {mod?.title ?? s.id}{hasParams && <span className="caret">{open === s.id ? "▾" : "▸"}</span>}
                  </button>
                  <button className="ghost" onClick={() => move(i, -1)} disabled={i === 0} aria-label="Move up">↑</button>
                  <button className="ghost" onClick={() => move(i, 1)} disabled={i === preset.slides.length - 1} aria-label="Move down">↓</button>
                </div>
                {!mod && <p className="why">Unknown slide id</p>}
                {skippedWhy[s.id] && <p className="why">Skipped: {skippedWhy[s.id]}</p>}
                {open === s.id && hasParams && (
                  <div className="params">
                    {Object.entries(mod.defaultParams as Record<string, unknown>).map(([k, def]) => (
                      <Param key={k} name={k} def={def} value={values[k]} onChange={(val) => setParam(s.id, k, val)} />
                    ))}
                  </div>
                )}
              </li>
            );
          })}
        </ol>
        {disabled.length > 0 && (
          <details className="off">
            <summary>Add a slide ({disabled.length} off)</summary>
            <ul>
              {disabled.map((id) => (
                <li key={id}><label className="check"><input type="checkbox" checked={false} onChange={() => toggle(id)} /> {SLIDES[id].title}
                  {!SLIDES[id].videoSafe && <small> (web only)</small>}</label></li>
              ))}
            </ul>
          </details>
        )}
      </section>

      <section>
        <h3>Narration</h3>
        <label>Captions
          <select value={n.captions} onChange={(e) => set({ narration: { ...n, captions: e.target.value as CaptionMode } })}>
            <option value="none">None (the slides speak for themselves)</option>
            <option value="template">Subtitles from templates</option>
            <option value="llm">Subtitles from the local LLM (rewind ai)</option>
          </select>
        </label>
        <label className="check"><input type="checkbox" checked={n.voice} onChange={(e) => set({ narration: { ...n, voice: e.target.checked } })} /> Voice (from rewind ai)</label>
      </section>

      <section>
        <h3>Music and video</h3>
        <label className="check"><input type="checkbox" checked={v.music_bed ?? true} onChange={(e) => set({ video: { ...v, music_bed: e.target.checked } })} /> Keep music under silent slides</label>
        <label className="check"><input type="checkbox" checked={v.beat_sync ?? false} onChange={(e) => set({ video: { ...v, beat_sync: e.target.checked } })} /> Cut on the beat</label>
        <label className="check"><input type="checkbox" checked={v.share_safe ?? false} onChange={(e) => set({ video: { ...v, share_safe: e.target.checked } })} /> Share-safe video (generated music, render only)</label>
        <label>Video length <small>(blank = natural; e.g. 90s, 2m)</small>
          <input value={v.target_length ?? ""} placeholder="natural" onChange={(e) => set({ video: { ...v, target_length: e.target.value.trim() || null } })} />
        </label>
      </section>

      <section>
        <h3>Web player</h3>
        <label>Next slide
          <select value={preset.web.advance ?? "tap"} onChange={(e) => set({ web: { ...preset.web, advance: e.target.value as "tap" | "auto" } })}>
            <option value="tap">When you tap (each slide waits for you)</option>
            <option value="auto">Automatically, like the video</option>
          </select>
        </label>
        <label className="check"><input type="checkbox" checked={preset.web.quizzes} onChange={(e) => set({ web: { ...preset.web, quizzes: e.target.checked } })} /> Quizzes</label>
        <label className="check"><input type="checkbox" checked={preset.web.autoplay} onChange={(e) => set({ web: { ...preset.web, autoplay: e.target.checked } })} /> Autoplay</label>
      </section>

      <section className="save">
        <label>Save as
          <input value={name} onChange={(e) => { setName(e.target.value); setStatus(null); }} aria-invalid={!nameOk} />
        </label>
        {!nameOk && <p className="why">Lowercase letters, digits, - and _.</p>}
        {nameOk && builtinName && <p className="hint">Saving under a built-in's name overrides it for you (delete to restore).</p>}
        <div className="buttons">
          {index.editable && <button className="primary" disabled={!nameOk || busy} onClick={save}>Save</button>}
          <button disabled={!nameOk} onClick={download}>Download YAML</button>
          {index.editable && index.user_presets?.includes(name) && <button className="danger" disabled={busy} onClick={remove}>Delete</button>}
        </div>
        {!index.editable && <p className="hint">This copy can't save. Put the YAML in ~/.config/rewind/presets, or edit from <code>rewind serve</code>.</p>}
        {status && <p className={status.ok ? "ok" : "why"} role="status">{status.text}</p>}
      </section>
    </aside>
  );
}

function Param({ name, def, value, onChange }: { name: string; def: unknown; value: unknown; onChange: (v: unknown) => void }) {
  const label = name.replace(/_/g, " ");
  if (typeof def === "boolean") {
    return <label className="check"><input type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} /> {label}</label>;
  }
  if (typeof def === "number") {
    return (
      <label>{label}
        <input type="number" value={String(value ?? def)} step={Number.isInteger(def) ? 1 : 0.1}
          onChange={(e) => e.target.value !== "" && onChange(Number(e.target.value))} />
      </label>
    );
  }
  if (typeof def === "string") {
    return <label>{label}<input value={String(value ?? "")} onChange={(e) => onChange(e.target.value)} /></label>;
  }
  return <JsonParam label={label} value={value} onChange={onChange} />;
}

function JsonParam({ label, value, onChange }: { label: string; value: unknown; onChange: (v: unknown) => void }) {
  const [text, setText] = useState(JSON.stringify(value));
  const [bad, setBad] = useState(false);
  return (
    <label>{label}
      <input value={text} aria-invalid={bad} onChange={(e) => {
        setText(e.target.value);
        try { onChange(JSON.parse(e.target.value)); setBad(false); } catch { setBad(true); }
      }} />
    </label>
  );
}
