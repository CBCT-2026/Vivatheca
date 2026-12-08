import type { Dictionary } from './i18n/dictionaries';

// One list for the top bar on every page (homepage, inner pages and the phone menu).
// Surfaces the platform's core clinical tools directly from every page.
export function primaryLinks(t: Dictionary, onHome = false) {
  void onHome;
  return [
    { label: t.nav.models, href: '/models' },
    { label: t.nav.show, href: '/show' },
    { label: t.nav.print, href: '/print' },
    { label: t.nav.create, href: '/create' },
    { label: t.nav.students, href: '/learn' },
    { label: t.nav.about, href: '/about' },
  ];
}

// The logo always goes to the homepage. Every page header must use this.
export const homeHref = '/';
