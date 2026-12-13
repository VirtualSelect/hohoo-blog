import type { Locale } from "./site-types.ts";
import { signalFromHash } from "./radar-desk.mjs";

// The locale itself is the path for the English and Traditional Chinese home.
export function localizedPath(locale: Locale, route: string) {
  const prefix = locale === "zh-CN" ? "" : "/" + locale;
  return route ? prefix + "/" + route : prefix || "/";
}

// Old homepage bookmarks with a fragment never send it to the server.
export function blogFragmentTarget(
  locale: Locale,
  hash: string,
  search: string,
) {
  if (
    !/^#(?:atlas-[\w-]+|research-routes|concept-map-heading|theme-object|home-artwork-title|(?:track|plans|step)-[\w-]+)$/.test(
      hash,
    )
  )
    return null;
  return localizedPath(locale, "explore") + search + hash;
}

// A signal being read has the same ID in all languages. Translated headings,
// missing signals and arbitrary hashes have no such guarantee.
export function languageUrl(
  locale: Locale,
  route: string,
  currentHref: string,
  readerAnchor?: string,
) {
  const url = new URL(currentHref);
  const keepSignal =
    route === "radar" &&
    url.hash === "#" + readerAnchor &&
    signalFromHash(url.hash);
  return (
    localizedPath(locale, route) + url.search + (keepSignal ? url.hash : "")
  );
}
