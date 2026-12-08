'use client';

import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useI18n } from './i18n/context';
import { plain, Ruby } from './i18n/ruby';
import { showPart, type ModelViewerElement } from './model-parts';

type HeroMode = 'impacted' | 'normal';

const HERO_MODELS: Record<HeroMode, string> = {
  impacted: '/models/impacted-molar-half-head.glb',
  normal: '/models/wisdom-tooth-normal-half-head.glb',
};

const HERO_LAYERS = [
  { key: 'ghost_head', materials: ['ghost_head'] },
  { key: 'gum', materials: ['gum'] },
  { key: 'bone', materials: ['mandible', 'mandible_cut_faces', 'skull'] },
] as const;

export function HeroModelStage() {
  const { t } = useI18n();
  const [ready, setReady] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [mode, setMode] = useState<HeroMode>('impacted');
  const [hidden, setHidden] = useState<string[]>([]);
  const hiddenRef = useRef<string[]>([]);
  const viewerRef = useRef<ModelViewerElement>(null);

  useEffect(() => {
    let active = true;
    (self as unknown as { ModelViewerElement?: object }).ModelViewerElement = {
      dracoDecoderLocation: '/development/vendor/draco/',
    };
    import('@google/model-viewer')
      .then(() => { if (active) setReady(true); })
      .catch(() => { /* static poster remains visible */ });
    return () => { active = false; };
  }, []);

  const layers = useMemo(() => HERO_LAYERS, []);

  useEffect(() => {
    const el = viewerRef.current;
    if (!el || !ready) return;
    const onLoad = () => {
      const currentHidden = hiddenRef.current;
      layers.forEach((layer) => {
        if (currentHidden.includes(layer.key)) {
          layer.materials.forEach((mat) => showPart(el, mat, false));
        }
      });
      setLoaded(true);
    };
    el.addEventListener('load', onLoad);
    if (el.loaded) onLoad();
    return () => el.removeEventListener('load', onLoad);
  }, [ready, mode, layers]);

  const switchMode = (next: HeroMode) => {
    if (next === mode) return;
    setMode(next);
  };

  const toggleLayer = (key: string) => {
    const next = hidden.includes(key) ? hidden.filter((k) => k !== key) : [...hidden, key];
    hiddenRef.current = next;
    setHidden(next);
    const el = viewerRef.current;
    const layer = layers.find((l) => l.key === key);
    if (el && layer) {
      layer.materials.forEach((mat) => showPart(el, mat, !next.includes(key)));
    }
  };

  const modelViewer = ready
    ? React.createElement('model-viewer', {
      ref: viewerRef,
      src: HERO_MODELS[mode],
      poster: '/assets/renders/wisdom-tooth-hero.webp',
      alt: plain(mode === 'impacted' ? t.wisdom.impactedAlt : t.wisdom.normalAlt),
      'camera-controls': true,
      'touch-action': 'pan-y',
      'camera-orbit': '86deg 88deg 0.36m',
      'camera-target': '0.025m 0.024m -0.030m',
      'field-of-view': '28deg',
      'max-camera-orbit': 'auto auto 1.2m',
      'shadow-intensity': '0.65',
      'environment-image': 'neutral',
      'interaction-prompt': 'none',
      loading: 'eager',
      className: 'hero-mv',
    })
    : null;

  return (
    <figure className="hero-visual hero-theatre" aria-label={plain(t.hero.imageAlt)}>
      <div className="hero-theatre-bar">
        <div className="hero-mode-switch" role="group" aria-label={plain(t.compare.which)}>
          <button type="button" aria-pressed={mode === 'impacted'} onClick={() => switchMode('impacted')}>
            <Ruby text={t.compare.impacted} />
          </button>
          <button type="button" aria-pressed={mode === 'normal'} onClick={() => switchMode('normal')}>
            <Ruby text={t.compare.normal} />
          </button>
        </div>
        <div className="hero-layer-pills" role="group" aria-label={plain(t.parts.group)}>
          {layers.map((layer) => (
            <button
              key={layer.key}
              type="button"
              aria-pressed={!hidden.includes(layer.key)}
              onClick={() => toggleLayer(layer.key)}
            >
              <Ruby text={t.parts.names[layer.key] ?? layer.key} />
            </button>
          ))}
        </div>
      </div>

      <div className="hero-stage-canvas">
        <img
          src="/assets/renders/wisdom-tooth-hero.webp"
          alt={plain(t.hero.imageAlt)}
          width="1536"
          height="1024"
          fetchPriority="high"
          className={loaded ? 'hero-poster is-loaded' : 'hero-poster'}
        />
        {modelViewer}
      </div>

      <div className="hero-theatre-footer">
        <figcaption data-justify-skip="">
          <Ruby text={t.hero.caption} />
        </figcaption>
        <div className="hero-theatre-links">
          <a href="/models/impacted-wisdom-tooth"><Ruby text={t.compare.both} /></a>
          <a href="/show?model=impacted-wisdom-tooth"><Ruby text={t.show.fullscreen} /></a>
        </div>
      </div>
    </figure>
  );
}
