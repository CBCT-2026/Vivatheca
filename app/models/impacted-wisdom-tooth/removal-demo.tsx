'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useI18n } from '../../i18n/context';
import { plain, Ruby } from '../../i18n/ruby';

type AnimatedModelViewer = HTMLElement & {
  animationName?: string;
  availableAnimations?: string[];
  currentTime?: number;
  duration?: number;
  paused?: boolean;
  timeScale?: number;
  cameraOrbit?: string;
  cameraTarget?: string;
  fieldOfView?: string;
  play?: (options?: { repetitions?: number; pingpong?: boolean }) => void;
  pause?: () => void;
  jumpCameraToGoal?: () => void;
};

const DEFAULT_DURATION = 24;
const INITIAL_TIME = 0.4;

const STEP_TIMES = [
  { id: 'baseline', seek: 0.4, end: 1.5 },
  { id: 'ostectomy', seek: 3.2, end: 6.5 },
  { id: 'sectioning', seek: 8.8, end: 11.5 },
  { id: 'luxator', seek: 13.4, end: 16.5 },
  { id: 'forceps', seek: 18.8, end: DEFAULT_DURATION + 1 },
] as const;

type ViewPreset = {
  id: 'side' | 'closeup' | 'above';
  orbit: string;
  target: string;
  fov: string;
};

const VIEWS: readonly ViewPreset[] = [
  { id: 'side', orbit: '74deg 70deg 0.215m', target: '0.028m 0.004m -0.015m', fov: '30deg' },
  { id: 'closeup', orbit: '74deg 72deg 0.125m', target: '0.030m 0.003m -0.019m', fov: '28deg' },
  { id: 'above', orbit: '45deg 34deg 0.165m', target: '0.029m 0.004m -0.017m', fov: '30deg' },
];

function formatClock(seconds: number): string {
  const clamped = Math.max(0, Math.round(seconds));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function stepIndexForTime(seconds: number): number {
  for (let i = 0; i < STEP_TIMES.length; i += 1) {
    if (seconds < STEP_TIMES[i].end) return i;
  }
  return STEP_TIMES.length - 1;
}

export function RemovalDemo() {
  const { t } = useI18n();
  const r = t.wisdom.removal;
  const c = t.compare;

  const frameRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<AnimatedModelViewer | null>(null);

  const [ready, setReady] = useState(false);
  const [inView, setInView] = useState(false);
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [canFullscreen, setCanFullscreen] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<0.5 | 1>(1);
  const [duration, setDuration] = useState(DEFAULT_DURATION);
  const [time, setTime] = useState(INITIAL_TIME);
  const [activeView, setActiveView] = useState<ViewPreset['id']>('side');

  const reducedMotion = () =>
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Mount the animated 3D viewer only once the visitor scrolls near this section so
  // above-the-fold paired models keep full WebGL bandwidth.
  useEffect(() => {
    const node = frameRef.current;
    if (!node || typeof IntersectionObserver === 'undefined') {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting && entry.intersectionRatio >= 0.25)) {
          setInView(true);
          observer.disconnect();
        }
      },
      { rootMargin: '0px', threshold: [0.25] },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // Load local model-viewer + Draco decoder (never external gstatic.com).
  useEffect(() => {
    if (!inView) return;
    let active = true;
    (self as unknown as { ModelViewerElement?: object }).ModelViewerElement = {
      dracoDecoderLocation: '/development/vendor/draco/',
    };
    import('@google/model-viewer')
      .then(() => {
        if (active) {
          setReady(true);
          setCanFullscreen(Boolean(document.fullscreenEnabled));
        }
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [inView]);

  // Track fullscreen state for accurate aria-label / icon.
  useEffect(() => {
    const onFs = () => setIsFullscreen(document.fullscreenElement === frameRef.current);
    document.addEventListener('fullscreenchange', onFs);
    return () => document.removeEventListener('fullscreenchange', onFs);
  }, []);

  // Initialise animation cleanly on model load.
  useEffect(() => {
    const mv = viewerRef.current;
    if (!ready || !mv) return;

    const onLoad = () => {
      const anims = mv.availableAnimations ?? [];
      if (anims.includes('RemovalDemo')) {
        mv.animationName = 'RemovalDemo';
      } else if (anims.length > 0) {
        mv.animationName = anims[0];
      }
      mv.timeScale = speed;
      mv.pause?.();
      mv.currentTime = INITIAL_TIME;
      const d = mv.duration && mv.duration > 0 ? mv.duration : DEFAULT_DURATION;
      setDuration(d);
      setTime(INITIAL_TIME);
      setPlaying(false);
      setLoaded(true);
    };

    const onFinished = () => {
      setPlaying(false);
      const d = mv.duration && mv.duration > 0 ? mv.duration : DEFAULT_DURATION;
      setTime(d);
    };

    mv.addEventListener('load', onLoad);
    mv.addEventListener('finished', onFinished);
    return () => {
      mv.removeEventListener('load', onLoad);
      mv.removeEventListener('finished', onFinished);
    };
    // speed is synced in its own effect below so load handler stays stable.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

  // Keep timeScale in sync.
  useEffect(() => {
    const mv = viewerRef.current;
    if (mv) mv.timeScale = speed;
  }, [speed]);

  // Sync timeline scrubber smoothly while playing (~12 Hz to keep React overhead minimal).
  useEffect(() => {
    if (!playing) return;
    let rafId = 0;
    let lastReported = -1;
    const tick = () => {
      const mv = viewerRef.current;
      if (mv && typeof mv.currentTime === 'number') {
        if (Math.abs(mv.currentTime - lastReported) >= 0.08) {
          lastReported = mv.currentTime;
          setTime(mv.currentTime);
        }
        if (mv.paused) {
          setTime(mv.currentTime);
          setPlaying(false);
          return;
        }
      }
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [playing]);

  const togglePlay = useCallback(() => {
    const mv = viewerRef.current;
    if (!mv) return;
    if (playing) {
      mv.pause?.();
      setPlaying(false);
      return;
    }
    const d = mv.duration && mv.duration > 0 ? mv.duration : duration;
    if ((mv.currentTime ?? time) >= d - 0.15) {
      mv.currentTime = 0;
      setTime(0);
    }
    mv.timeScale = speed;
    mv.play?.({ repetitions: 1 });
    setPlaying(true);
  }, [playing, duration, time, speed]);

  const seekTo = useCallback((seconds: number) => {
    const mv = viewerRef.current;
    const clamped = Math.max(0, Math.min(duration, seconds));
    if (mv) {
      mv.currentTime = clamped;
    }
    setTime(clamped);
  }, [duration]);

  const selectStep = useCallback((index: number) => {
    const step = STEP_TIMES[index];
    if (!step) return;
    seekTo(step.seek);
  }, [seekTo]);

  const applyView = useCallback((preset: ViewPreset) => {
    setActiveView(preset.id);
    const mv = viewerRef.current;
    if (!mv) return;
    mv.cameraOrbit = preset.orbit;
    mv.cameraTarget = preset.target;
    mv.fieldOfView = preset.fov;
    if (reducedMotion()) mv.jumpCameraToGoal?.();
  }, []);

  const resetView = useCallback(() => {
    applyView(VIEWS[0]);
  }, [applyView]);

  const toggleFullscreen = useCallback(() => {
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else {
      void frameRef.current?.requestFullscreen?.();
    }
  }, []);

  const activeStepIndex = stepIndexForTime(time);
  const activeStep = r.steps[activeStepIndex] ?? r.steps[0];
  const atEnd = !playing && time >= duration - 0.15;
  const playLabel = playing ? r.pause : atEnd ? r.replay : r.play;

  const viewLabels: Record<ViewPreset['id'], string> = {
    side: r.viewSide,
    closeup: r.viewCloseup,
    above: r.viewAbove,
  };

  return (
    <section id="removal-demo" aria-labelledby="removal-demo-title" className="detail-block removal-section">
      <p className="eyebrow"><Ruby text={r.eyebrow} /></p>
      <h2 id="removal-demo-title"><Ruby text={r.heading} /></h2>
      <p><Ruby text={r.intro} /></p>

      <div className="removal-demo" ref={frameRef}>
        <div className="removal-top-bar">
          <div className="removal-views" role="group" aria-label={plain(r.viewsLabel)}>
            {VIEWS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                aria-pressed={activeView === preset.id}
                onClick={() => applyView(preset)}
              >
                <Ruby text={viewLabels[preset.id]} />
              </button>
            ))}
          </div>
          <div className="compare-right-controls">
            <button type="button" className="compare-reset" onClick={resetView}>
              <Ruby text={r.resetView} />
            </button>
            {canFullscreen ? (
              <button
                type="button"
                className="icon-button on-dark compare-fullscreen"
                onClick={toggleFullscreen}
                aria-label={plain(isFullscreen ? r.exitFullscreen : r.fullscreen)}
                title={plain(isFullscreen ? r.exitFullscreen : r.fullscreen)}
              >
                <svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="currentColor">
                  {isFullscreen ? (
                    <path d="M5 16h3v3h2v-5H5v2zm3-8H5v2h5V5H8v3zm6 11h2v-3h3v-2h-5v5zm2-11V5h-2v5h5V8h-3z" />
                  ) : (
                    <path d="M7 14H5v5h5v-2H7v-3zm-2-4h2V7h3V5H5v5zm12 7h-3v2h5v-5h-2v3zM14 5v2h3v3h2V5h-5z" />
                  )}
                </svg>
              </button>
            ) : null}
          </div>
        </div>

        <div className="removal-stage">
          <div className="removal-step-pill" aria-hidden="true">
            <span className="removal-step-dot" />
            <Ruby text={activeStep.label} />
          </div>
          {ready ? (
            React.createElement('model-viewer', {
              ref: viewerRef,
              src: '/models/impacted-wisdom-tooth-removal.glb',
              alt: plain(r.alt),
              'animation-name': 'RemovalDemo',
              'camera-controls': true,
              'touch-action': 'pan-y',
              'camera-orbit': VIEWS[0].orbit,
              'camera-target': VIEWS[0].target,
              'field-of-view': VIEWS[0].fov,
              'max-camera-orbit': 'auto auto 0.6m',
              'min-camera-orbit': 'auto auto 0.08m',
              'shadow-intensity': '0.55',
              'environment-image': 'neutral',
              exposure: '1.05',
              'interaction-prompt': 'none',
              loading: 'eager',
              className: 'removal-model',
            })
          ) : (
            <div className="removal-model compare-loading" role="status">
              <Ruby text={failed ? c.failed : c.loading} />
            </div>
          )}
        </div>

        <div className="removal-controls">
          <div className="removal-transport">
            <button
              type="button"
              className="removal-play"
              onClick={togglePlay}
              disabled={!loaded}
              aria-pressed={playing}
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="currentColor">
                {playing ? (
                  <path d="M6 5h4v14H6V5zm8 0h4v14h-4V5z" />
                ) : (
                  <path d="M8 5v14l11-7z" />
                )}
              </svg>
              <span><Ruby text={playLabel} /></span>
            </button>

            <div className="removal-scrubber-wrap">
              <input
                type="range"
                className="removal-scrubber"
                min={0}
                max={duration}
                step={0.05}
                value={Math.min(duration, Math.max(0, time))}
                disabled={!loaded}
                aria-label={plain(r.scrubber)}
                onChange={(event) => seekTo(Number(event.target.value))}
              />
              <span className="removal-clock" aria-hidden="true">
                {formatClock(time)} / {formatClock(duration)}
              </span>
            </div>

            <div className="removal-speed" role="group" aria-label={plain(r.speed)}>
              <button type="button" aria-pressed={speed === 0.5} onClick={() => setSpeed(0.5)}>
                0.5×
              </button>
              <button type="button" aria-pressed={speed === 1} onClick={() => setSpeed(1)}>
                1×
              </button>
            </div>
          </div>

          <div className="removal-steps" role="group" aria-label={plain(r.stepsLabel)}>
            {r.steps.map((step, index) => (
              <button
                key={step.id}
                type="button"
                data-step-id={step.id}
                aria-pressed={activeStepIndex === index}
                onClick={() => selectStep(index)}
              >
                <Ruby text={step.label} />
              </button>
            ))}
          </div>

          <div className="removal-caption" aria-live="polite">
            <p className="removal-caption-text">
              <strong><Ruby text={activeStep.label} /></strong> — <Ruby text={activeStep.caption} />
            </p>
            <p className="removal-caption-note"><Ruby text={r.note} /></p>
          </div>
        </div>
      </div>
    </section>
  );
}
