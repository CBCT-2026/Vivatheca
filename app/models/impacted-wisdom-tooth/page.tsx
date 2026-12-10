import { AfterHydration } from '../../script-mount';
import { JsonLd } from '../json-ld';
import { modelJsonLd } from '../jsonld';
import type { Metadata } from 'next';
import { PageHeader, SiteFooter } from '../../site-chrome';
import { catalogue, formatDate, licence, wisdomTooth } from '../catalogue';
import { Cited } from '../../learn/chrome';
import { CompareViewer } from '../compare';
import { CopyCitation } from './copy-citation';
import { disclaimerHref } from '../../disclaimer-text';
import { localeTags } from '../../i18n/config';
import { format } from '../../i18n/dictionaries';
import { ShowActions } from '../../show/quick';
import { getI18n } from '../../i18n/server';
import { plain, Ruby } from '../../i18n/ruby';
import { TermSources } from '../terms';
import { VideoSection } from '../../video-section';
import { WisdomClinicalImages } from '../../clinical-images';
import { RemovalDemo } from './removal-demo';

const model = catalogue.find((item) => item.slug === 'impacted-wisdom-tooth')!;

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getI18n();
  return {
    title: t.wisdom.title,
    description: t.wisdom.description,
    alternates: { canonical: '/models/impacted-wisdom-tooth' },
    openGraph: { url: '/models/impacted-wisdom-tooth', images: ['/assets/renders/wisdom-tooth-half-head.webp'] },
  };
}

export default async function WisdomToothPage() {
  const { t, locale } = await getI18n();
  const w = t.wisdom;
  const item = t.library.items[model.slug];
  const date = (iso: string) => formatDate(iso, localeTags[locale].intl);
  const reviewNote = <p className="prototype-note"><strong><Ruby text={t.disclaimer.notReviewed} /></strong> <Ruby text={t.disclaimer.model} /> <a href={disclaimerHref}><Ruby text={t.disclaimer.full} /></a></p>;
  return (
    <>
      <JsonLd data={modelJsonLd('impacted-wisdom-tooth')} />
      <a className="skip-link" href="#main-content"><Ruby text={t.common.skip} /></a>
      <PageHeader current="/models" />
      <main id="main-content" className="info-page model-page">
        <nav className="breadcrumb" aria-label={plain(w.breadcrumb)}><a href="/models"><Ruby text={t.library.eyebrow} /></a><span aria-hidden="true">/</span><span aria-current="page"><Ruby text={item.title} /></span></nav>
        <div className="info-intro">
          <p className="eyebrow"><Ruby text={item.specialty} /></p>
          <h1><Ruby text={item.title} /></h1>
          <TermSources label={t.library.termsLabel} terms={model.terms} />
          <ShowActions slug="impacted-wisdom-tooth">
            <a className="button button-secondary button-compact" href="/print?model=impacted-wisdom-tooth"><Ruby text={t.nav.print} /></a>
            <a className="button button-secondary button-compact" href="/models/impacted-wisdom-tooth/options/"><Ruby text={w.optionsLink} /></a>
            <a className="button button-secondary button-compact" href="/create?model=impacted-molar"><Ruby text={w.makeInfo} /></a>
          </ShowActions>
          <p><Ruby text={item.summary} /></p>
        </div>

        <CompareViewer
          impacted={{ glb: wisdomTooth.impacted.glb, alt: plain(w.impactedAlt), orbit: '86deg 88deg 0.36m', target: '0.025m 0.020m -0.028m', fov: '28deg' }}
          normal={{ glb: wisdomTooth.normal.glb, alt: plain(w.normalAlt), orbit: '86deg 88deg 0.36m', target: '0.025m 0.020m -0.028m', fov: '28deg' }}
          presets={[
            { id: 'side', label: t.compare.viewSide, orbit: '86deg 88deg 0.36m', target: '0.025m 0.020m -0.028m', fov: '28deg' },
            { id: 'closeup', label: t.compare.viewCloseup, orbit: '86deg 88deg 0.15m', target: '0.030m -0.006m -0.014m', fov: '26deg' },
            { id: 'lingual', label: t.compare.viewLingual, orbit: '-92deg 84deg 0.18m', target: '0.026m -0.002m -0.010m', fov: '28deg' },
            { id: 'oblique', label: t.compare.viewOblique, orbit: '42deg 82deg 0.24m', target: '0.024m -0.002m -0.005m', fov: '28deg' },
          ]}
        />
        {/* "Use this model" panel: links to a view, pictures, credit, embed (public/share-tools.js). */}
        <div data-vt-share="" data-vt-scope=".compare" />
        <AfterHydration src="/share-tools.js" />
        <div className="model-disclaimer">{reviewNote}</div>
        <RemovalDemo />
        <div className="model-disclaimer">{reviewNote}</div>
        <section aria-labelledby="options-title" className="detail-block">
          <h2 id="options-title"><Ruby text={w.optionsHeading} /></h2>
          <p><Ruby text={w.optionsText} /></p>
          <a className="button button-compact" href="/models/impacted-wisdom-tooth/options/"><Ruby text={w.optionsLink} /></a>
        </section>
        <VideoSection slug="impacted-wisdom-tooth" />
        <WisdomClinicalImages t={t} />

        <div className="model-details">
          <section aria-labelledby="downloads-title" className="detail-block detail-downloads">
            <h2 id="downloads-title"><Ruby text={w.download} /></h2>
            <ul className="file-list">
              {wisdomTooth.files.map((file, index) => (
                <li key={file.href}><a href={file.href} download><img aria-hidden="true" src="/icons/download.svg" width="20" height="20" alt="" /><Ruby text={w.files[index]} /></a><span>{file.size}</span></li>
              ))}
            </ul>
            {reviewNote}
            <p className="detail-note"><Ruby text={w.licence} /> <a href={licence.href} target="_blank" rel="noreferrer">{licence.name}</a>. <Ruby text={w.licenceText} /></p>
            <div className="detail-actions">
              <a className="button button-compact" href="/print?model=impacted-wisdom-tooth"><Ruby text={t.print.customise} /></a>
              <a className="button button-secondary button-compact" href="/create?model=impacted-molar"><Ruby text={w.makeInfo} /></a>
            </div>
          </section>

          <section aria-labelledby="details-title" className="detail-block">
            <h2 id="details-title"><Ruby text={w.details} /></h2>
            <dl className="fact-list">
              <div><dt><Ruby text={w.versionLabel} /></dt><dd><Ruby text={format(w.versionValue, { v: model.version, date: date(model.updated) })} /></dd></div>
              <div><dt><Ruby text={w.statusLabel} /></dt><dd><Ruby text={w.statusValue} /></dd></div>
              <div><dt><Ruby text={w.pairLabel} /></dt><dd><Ruby text={item.pairing} /></dd></div>
            </dl>

            <h3><Ruby text={w.showsHeading} /></h3>
            <ul className="plain-list">{w.shows.map((text) => <li key={text}><Cited text={text} label={w.citeLabel} /></li>)}</ul>

            <h3><Ruby text={w.normalHeading} /></h3>
            <p><Cited text={w.normalMethod} label={w.citeLabel} /></p>

            <h3><Ruby text={w.simplifiedHeading} /></h3>
            <ul className="plain-list">{w.simplifications.map((text) => <li key={text}><Cited text={text} label={w.citeLabel} /></li>)}</ul>

            <h3><Ruby text={w.sourcesHeading} /></h3>
            {w.sourcesNote ? <p className="detail-note"><Ruby text={w.sourcesNote} /></p> : null}
            <ol className="source-list" lang="en">{wisdomTooth.sources.map((source, index) => <li key={source.text} id={`src-${index + 1}`}>{source.text}{source.href ? <> <a className="url" href={source.href} target="_blank" rel="noreferrer">{source.href.replace('https://', '')}</a></> : null}</li>)}</ol>

            <h3><Ruby text={w.changelogHeading} /></h3>
            <ul className="plain-list">{w.changelog.map((entry) => <li key={entry.version}><strong>{entry.version}</strong> ({date(wisdomTooth.changelogDates[entry.version])}): <Ruby text={entry.text} /></li>)}</ul>

            <h3><Ruby text={w.creditHeading} /></h3>
            <CopyCitation text={wisdomTooth.citation} />
          </section>
        </div>

        <aside className="report-band" aria-labelledby="report-title">
          <div>
            <h2 id="report-title"><Ruby text={w.reportHeading} /></h2>
            <p><Ruby text={w.reportText} /></p>
          </div>
          <a className="button button-light" href="/report?model=impacted-wisdom-tooth"><Ruby text={t.nav.report} /></a>
        </aside>
      </main>
      <SiteFooter />
    </>
  );
}
