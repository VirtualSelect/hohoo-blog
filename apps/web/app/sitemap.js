import { isIndexable } from "../lib/page-metadata";
import { locales, getContent } from "../lib/content";
import { localizedPath } from "../lib/navigation";
export default function sitemap() {
  return locales.flatMap((locale) =>
    getContent(locale)
      .routes.filter((route) => isIndexable(getContent(locale), route))
      .map((route) => ({
        url: "https://huhohoo.com" + localizedPath(locale, route),
      })),
  );
}
