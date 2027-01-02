import type { Metadata } from 'next';
import { JsonLd } from './json-ld';
import { collectionJsonLd } from './jsonld';
import { PageHeader, SiteFooter } from '../site-chrome';
import { catalogue, flagshipModels, isFlagship, licence, type CatalogueModel } from './catalogue';
import { sortBySpecialty } from './sort';
import { disclaimerHref } from '../disclaimer-text';
import { format } from '../i18n/dictionaries';
import { getI18n } from '../i18n/server';
import { plain, Ruby } from '../i18n/ruby';
import { videos } from '../videos';
import { TermSources } from './terms';
import { currentReview } from './reviews';
import { FavouriteStar, MyModels } from '../show/quick';
import { disciplineHref, disciplines, isDiscipline, modelDisciplines } from './disciplines';

import { showSpecs } from '../show/models';
import printSets from '../../public/print/sets.json';

const printableSlugs = new Set(Object.keys(printSets));

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getI18n();
  return {
    title: t.library.title,
    description: t.library.description,
    alternates: { canonical: '/models' },
    openGraph: { url: '/models', images: ['/assets/og-image.jpg'] },
  };
}

// Static pages under public/ need their trailing slash, which next/link removes.
function CardLink({ href, children }: { href: string; children: React.ReactNode }) {
  return href.endsWith('/') ? <a href={href} className="library-card-link">{children}</a> : <a href={href} className="library-card-link">{children}</a>;
}

type I18nContext = Awaited<ReturnType<typeof getI18n>>;

function ModelCard({ model, headingLevel, eager = false, t, locale }: { model: CatalogueModel; headingLevel: 'h2' | 'h3'; eager?: boolean; t: I18nContext['t']; locale: I18nContext['locale'] }) {
  const l = t.library;
  const item = l.items[model.slug];
  const reviewed = currentReview(model.slug);
  const video = videos[model.slug]?.[locale === 'ja' ? 'ja' : 'en'];
  const canPrint = printableSlugs.has(model.slug);
  const canShow = Boolean(showSpecs[model.slug]);
  const flagship = isFlagship(model.slug);
  const Heading = headingLevel;
  return (
    <li className={`library-card${flagship ? ' library-card-flagship' : ''}`}>
      <CardLink href={model.href}>
        <span className="library-card-media">
          <img src={model.image} alt="" width="1200" height="800" loading={eager ? undefined : 'lazy'} />
          {flagship ? <span className="library-flagship-badge"><span className="library-flagship-dot" aria-hidden="true" /><Ruby text={l.flagshipBadge} /></span> : null}
          {video ? <span className="library-video-badge"><Ruby text={l.videoBadge} /> · {video.seconds}s</span> : null}
        </span>
        <div className="library-card-body">
          <p className="library-meta"><span className="spec-icon" aria-hidden="true" style={{ ['--icon' as string]: `url(/icons/health/${model.icon}.svg)` }} /><Ruby text={item.specialty} /></p>
          <Heading><Ruby text={item.title} /></Heading>
          <p><Ruby text={item.summary} /></p>
          <ul className="library-tags" aria-label={plain(l.factsLabel)}>
            <li><Ruby text={item.pairing} /></li>
            {canPrint ? <li className="tag-capability"><Ruby text={l.printReady} /></li> : null}
            {canShow ? <li className="tag-capability"><Ruby text={l.showReady} /></li> : null}
            <li>{format(l.version, { v: model.version })}</li>
            <li>{reviewed ? <Ruby text={format(t.review.reviewed, { name: reviewed.reviewer, credentials: reviewed.credentials, date: reviewed.date })} /> : <Ruby text={l.notReviewed} />}</li>
            <li lang="en">{(model.licence ?? licence).name}</li>
          </ul>
        </div>
      </CardLink>
      <FavouriteStar slug={model.slug} />
      <TermSources label={l.termsLabel} terms={model.terms} />
      {video ? <a className="library-video-link" href={`${model.href}#video`}><Ruby text={format(l.watchVideo, { s: String(video.seconds) })} /><span className="visually-hidden">: {plain(item.title)}</span></a> : null}
    </li>
  );
}

export default async function ModelsPage({ searchParams }: { searchParams?: Promise<{ discipline?: string | string[] }> }) {
  const { t, locale } = await getI18n();
  const l = t.library;
  const d = t.footer.disciplines;
  const params = (await searchParams) ?? {};
  const requested = Array.isArray(params.discipline) ? params.discipline[0] : params.discipline;
  const active = isDiscipline(requested) ? requested : null;
  const shown = active ? catalogue.filter((m) => modelDisciplines[m.slug]?.includes(active)) : catalogue;
  const filteredFlagships = active ? flagshipModels.filter((m) => modelDisciplines[m.slug]?.includes(active)) : [];
  const filteredRest = active ? sortBySpecialty(shown.filter((m) => !isFlagship(m.slug)), l.items, locale) : [];
  const restModels = active ? [] : sortBySpecialty(catalogue.filter((m) => !isFlagship(m.slug)), l.items, locale);
  return (
    <>
      <JsonLd data={collectionJsonLd()} />
      <a className="skip-link" href="#main-content"><Ruby text={t.common.skip} /></a>
      <PageHeader current="/models" />
      <main id="main-content" className="info-page">
        <div className="info-intro">
          <p className="eyebrow"><Ruby text={l.eyebrow} /></p>
          <h1><Ruby text={l.heading} /></h1>
          <p><Ruby text={l.intro} /> <a href={licence.href} target="_blank" rel="noreferrer">{licence.name}</a>. <Ruby text={l.licenceOther} /></p>
          <p className="prototype-note"><strong><Ruby text={l.reviewLead} /></strong> <Ruby text={t.disclaimer.model} /> <a href={disclaimerHref}><Ruby text={t.disclaimer.full} /></a></p>
        </div>

        <MyModels />
        <p className="quick-more"><a className="text-link" href="/show"><Ruby text={t.show.homeHeading} /> <img aria-hidden="true" className="ui-icon" src="/icons/arrow_forward.svg" width="20" height="20" alt="" /></a></p>

        <nav className="discipline-filter" aria-label={plain(d.label)}>
          <ul>
            <li><a href="/models" aria-current={active ? undefined : 'page'}><Ruby text={d.all} /></a></li>
            {disciplines.map((key) => <li key={key}><a href={disciplineHref(key)} aria-current={active === key ? 'page' : undefined}><Ruby text={d.items[key]} /></a></li>)}
          </ul>
        </nav>

        {active ? (
          <>
            <p className="discipline-showing" role="status"><Ruby text={format(d.showing, { name: d.items[active] })} /></p>
            <ul className="library-grid showcase-grid" aria-label={plain(l.listLabel)}>
              {[...filteredFlagships, ...filteredRest].map((model) => (
                <ModelCard key={model.slug} model={model} headingLevel="h2" t={t} locale={locale} />
              ))}
            </ul>
          </>
        ) : (
          <>
            <section className="flagship-section" aria-labelledby="flagship-heading">
              <div className="collection-tier-head">
                <h2 id="flagship-heading"><Ruby text={l.flagshipsHeading} /></h2>
                <p><Ruby text={l.flagshipsIntro} /></p>
              </div>
              <ul className="library-grid showcase-grid flagship-grid" aria-label={plain(l.flagshipsListLabel)}>
                {flagshipModels.map((model, idx) => (
                  <ModelCard key={model.slug} model={model} headingLevel="h3" eager={idx < 2} t={t} locale={locale} />
                ))}
              </ul>
            </section>
            <section className="collection-rest-section" aria-labelledby="more-models-heading">
              <div className="collection-tier-head">
                <h2 id="more-models-heading"><Ruby text={l.moreModelsHeading} /></h2>
                <p><Ruby text={l.moreModelsIntro} /></p>
              </div>
              <ul className="library-grid" aria-label={plain(l.moreModelsListLabel)}>
                {restModels.map((model) => (
                  <ModelCard key={model.slug} model={model} headingLevel="h3" t={t} locale={locale} />
                ))}
              </ul>
            </section>
          </>
        )}

        <section className="library-next" aria-labelledby="next-title">
          <h2 id="next-title"><Ruby text={l.nextHeading} /></h2>
          <p><Ruby text={l.nextText} /></p>
          <p><Ruby text={l.askText} />{l.askGap}<a href="/contribute"><Ruby text={l.askLink} /></a>{l.askEnd}</p>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
