'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { disclaimerHref } from '../disclaimer-text';
import { useI18n } from '../i18n/context';
import { format } from '../i18n/dictionaries';
import { plain, Ruby } from '../i18n/ruby';
import { baseName, showPart, type ModelViewerElement } from '../model-parts';
import { AfterHydration } from '../script-mount';
import { currentReview } from '../models/reviews';
import { FavouriteStar } from './quick';
import type { ShowSpec, ShowView } from './models';

// Show mode: one model filling the screen, with only what is needed while a patient watches:
// the views to switch between, reset, full screen, a star, and a link to the full page.
// The review status and model disclaimer stay on screen.
export function ShowViewer({ slug, spec, pageHref, initialView }: { slug: string; spec: ShowSpec; pageHref: string; initialView?: string }) {
  const { t } = useI18n();
  const s = t.show;
  const item = t.library.items[slug];
  const reviewed = currentReview(slug);
  const frame = useRef<HTMLDivElement>(null);
  const viewer = useRef<ModelViewerElement>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [full, setFull] = useState(false);
  const [canFull, setCanFull] = useState(false);
  const start = Math.max(0, spec.views.findIndex((v) => v.id === initialView));
  const [index, setIndex] = useState(start);
  const layers = useMemo(() => spec.layers ?? [], [spec.layers]);
  const defaultHidden = useMemo(() => layers.filter((l) => l.defaultHidden).map((l) => l.key), [layers]);
  const [hiddenLayers, setHiddenLayers] = useState<string[]>(defaultHidden);
  const hiddenLayersRef = useRef<string[]>(defaultHidden);
  const view = spec.views[index];
  const presets = useMemo(() => spec.presets ?? [], [spec.presets]);
  const [activePreset, setActivePreset] = useState<string>(presets[0]?.id ?? '');

  const labelOf = useCallback((v: ShowView) => {
    if (v.age) return format(s.age, { n: v.age.replace('.5', '½') });
    if (v.step) return format(s.step, { n: v.step });
    return (s.views as Record<string, string>)[v.label] ?? v.label;
  }, [s]);

  useEffect(() => {
    let active = true;
    // Draco-compressed models: the decoder is served from this site (as in app/ui.tsx).
    (self as unknown as { ModelViewerElement?: object }).ModelViewerElement = { dracoDecoderLocation: '/development/vendor/draco/' };
    import('@google/model-viewer').then(() => { if (active) { setReady(true); setCanFull(Boolean(document.fullscreenEnabled)); } }).catch(() => { if (active) setFailed(true); });
    const onFull = () => setFull(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFull);
    return () => { active = false; document.removeEventListener('fullscreenchange', onFull); };
  }, []);

  // Hide default overlays and reapply any toggled quick layers each time a model loads.
  useEffect(() => {
    const el = viewer.current;
    if (!el || !ready) return;
    const onLoad = () => {
      const names = new Set((el.model?.materials ?? []).map((m) => baseName(m.name)));
      names.forEach((name) => showPart(el, name, true));
      (view.hide ?? []).forEach((name) => showPart(el, name, false));
      const hidden = hiddenLayersRef.current;
      layers.forEach((layer) => {
        if (hidden.includes(layer.key)) layer.materials.forEach((m) => showPart(el, m, false));
      });
      el.cameraOrbit = view.orbit ?? spec.orbit ?? '0deg 75deg auto';
      el.cameraTarget = view.target ?? spec.target ?? 'auto auto auto';
      el.fieldOfView = view.fov ?? spec.fov ?? '30deg';
      setLoading(false);
      setFailed(false);
    };
    const onError = () => { setLoading(false); setFailed(true); };
    el.addEventListener('load', onLoad);
    el.addEventListener('error', onError);
    if (el.loaded) onLoad();
    return () => { el.removeEventListener('load', onLoad); el.removeEventListener('error', onError); };
  }, [ready, view, layers, spec]);

  // Keep the chosen view in the address, so a bookmark or shared link opens on it.
  const choose = useCallback((i: number) => {
    const next = (i + spec.views.length) % spec.views.length;
    if (next === index) return;
    const el = viewer.current;
    // Only show loading spinner when switching to a different GLB file.
    if (spec.views[next].glb !== spec.views[index].glb || !el?.loaded) setLoading(true);
    setIndex(next);
    setActivePreset(presets[0]?.id ?? '');
    try { history.replaceState(null, '', `/show?model=${slug}&view=${spec.views[next].id}`); } catch { /* ignore */ }
  }, [index, slug, spec.views, presets]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target?.closest('input, textarea, model-viewer')) return;
      if (e.key === 'ArrowRight') choose(index + 1);
      if (e.key === 'ArrowLeft') choose(index - 1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [choose, index]);

  const toggleLayer = (key: string) => {
    const next = hiddenLayers.includes(key) ? hiddenLayers.filter((k) => k !== key) : [...hiddenLayers, key];
    hiddenLayersRef.current = next;
    setHiddenLayers(next);
    const el = viewer.current;
    const layer = layers.find((l) => l.key === key);
    if (el && layer) layer.materials.forEach((m) => showPart(el, m, !next.includes(key)));
  };

  const applyPreset = (id: string, orbit: string, target: string, fov?: string) => {
    const el = viewer.current;
    setActivePreset(id);
    if (!el) return;
    el.cameraOrbit = orbit;
    el.cameraTarget = target;
    if (fov) el.fieldOfView = fov;
    if (typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches) el.jumpCameraToGoal?.();
  };

  const reset = () => {
    const el = viewer.current;
    setActivePreset(presets[0]?.id ?? '');
    if (!el) return;
    el.cameraOrbit = view.orbit ?? spec.orbit ?? '0deg 75deg auto';
    el.cameraTarget = view.target ?? spec.target ?? 'auto auto auto';
    el.fieldOfView = view.fov ?? spec.fov ?? '30deg';
    if (typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches) el.jumpCameraToGoal?.();
    hiddenLayersRef.current = defaultHidden;
    setHiddenLayers(defaultHidden);
    layers.forEach((layer) => layer.materials.forEach((m) => showPart(el, m, !defaultHidden.includes(layer.key))));
    (view.hide ?? []).forEach((name) => showPart(el, name, false));
  };
  const toggleFull = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void frame.current?.requestFullscreen?.();
  };

  const title = plain(item?.title ?? slug);
  const modelViewer = React.createElement('model-viewer', {
    ref: viewer,
    src: view.glb,
    alt: `${title}: ${plain(labelOf(view))}`,
    'camera-controls': true,
    'touch-action': 'none',
    'camera-orbit': view.orbit ?? spec.orbit ?? '0deg 75deg auto',
    'camera-target': view.target ?? spec.target,
    ...(view.fov ?? spec.fov ? { 'field-of-view': view.fov ?? spec.fov } : {}),
    'max-camera-orbit': 'auto auto 1.6m',
    'shadow-intensity': '0.7',
    'environment-image': 'neutral',
    'interaction-prompt': 'none',
    className: 'show-model',
  });

  return (
    <div className="show-frame" ref={frame}>
      {/* Labels on the model: public/model-labels.js; chairside Draw & Visit Pack: public/share-tools.js. */}
      <AfterHydration src="/model-labels.js" />
      <AfterHydration src="/share-tools.js" />
      <header className="show-bar">
        <a className="show-brand" href="/" aria-label={plain(t.common.home)}><img src="/brand/vivatheca-logo-primary.svg" alt="Vivatheca" width="53" height="40" /></a>
        <h1 className="show-title"><Ruby text={item?.title ?? slug} /></h1>
        <div className="show-bar-actions">
          <FavouriteStar slug={slug} />
          {canFull ? <button type="button" className="show-button" onClick={toggleFull} aria-pressed={full}><img aria-hidden="true" src="/icons/fullscreen.svg" width="20" height="20" alt="" /><span><Ruby text={full ? s.exitFullscreen : s.fullscreen} /></span></button> : null}
          <a className="show-button" href={pageHref} title={plain(s.detailsLong)}><span><Ruby text={s.details} /></span></a>
          <a className="show-button" href="/show"><img aria-hidden="true" src="/icons/close.svg" width="20" height="20" alt="" /><span><Ruby text={s.close} /></span></a>
        </div>
      </header>

      <div className={spec.stage === 'dark' ? 'show-stage is-dark' : 'show-stage'}>
        {ready && !failed ? modelViewer : null}
        {failed ? <p className="show-status" role="alert"><Ruby text={s.failed} /> <a href={pageHref}><Ruby text={s.details} /></a></p> : loading ? <p className="show-status" role="status"><Ruby text={s.loading} /></p> : null}
        <div className="show-chairside-bar" data-vt-chairside={slug} data-vt-scope=".show-frame" />
        <button type="button" className="show-button show-reset" onClick={reset}><Ruby text={s.reset} /></button>
      </div>

      <div className="show-controls">
        {spec.views.length > 1 || presets.length > 0 || layers.length > 0 ? (
          <div className="show-controls-row">
            {spec.views.length > 1 ? (
              <div className="show-views" role="group" aria-label={plain(s.viewsLabel)}>
                {spec.views.map((v, i) => <button key={v.id} type="button" aria-pressed={i === index} onClick={() => choose(i)}><Ruby text={labelOf(v)} /></button>)}
              </div>
            ) : null}
            {presets.length > 0 ? (
              <div className="show-presets" role="group" aria-label={plain(t.compare.viewsLabel)}>
                {presets.map((preset) => (
                  <button key={preset.id} type="button" aria-pressed={activePreset === preset.id} onClick={() => applyPreset(preset.id, preset.orbit, preset.target, preset.fov)}>
                    <Ruby text={t.compare[preset.labelKey]} />
                  </button>
                ))}
              </div>
            ) : null}
            {layers.length > 0 ? (
              <div className="show-layers" role="group" aria-label={plain(t.parts.group)}>
                {layers.map((layer) => (
                  <button key={layer.key} type="button" aria-pressed={!hiddenLayers.includes(layer.key)} onClick={() => toggleLayer(layer.key)}>
                    <Ruby text={t.parts.names[layer.key] ?? layer.key} />
                  </button>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
        <p className="show-hint"><Ruby text={s.hint} /></p>
        <p className="show-disclaimer"><strong>{reviewed ? <Ruby text={format(t.review.reviewed, { name: reviewed.reviewer, credentials: reviewed.credentials, date: reviewed.date })} /> : <Ruby text={t.disclaimer.notReviewed} />}</strong> <Ruby text={t.disclaimer.model} /> <a href={disclaimerHref}><Ruby text={t.disclaimer.full} /></a>{t.disclaimer.translationNote ? <> <Ruby text={t.disclaimer.translationNote} /></> : null}</p>
      </div>
    </div>
  );
}
