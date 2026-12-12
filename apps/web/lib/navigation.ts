import type { Locale } from "./site-types.ts";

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

// Locale changes open the same page from the top, dropping any stale fragment.
export function languageUrl(
  locale: Locale,
  route: string,
  currentHref: string,
) {
  const url = new URL(currentHref);
  return localizedPath(locale, route) + url.search;
}
