import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { radarSearchManifest } from "./search-index.mjs";

export function writeSearchIndexes(app, locale, search, sections, items) {
  const directory = path.join(app, "public", "search");
  fs.mkdirSync(directory, { recursive: true });
  function write(rows) {
    const json = JSON.stringify(rows);
    const hash = createHash("sha256").update(json).digest("hex").slice(0, 16);
    const name = `${locale}-${hash}.json`;
    fs.writeFileSync(path.join(directory, name), json);
    return "/search/" + name;
  }
  const prefix = locale === "zh-CN" ? "" : "/" + locale;
  const radarSearchUrl = write(
    items.map((item) => ({
      id: item.id,
      title: item.title,
      description: item.summary,
      type: "radar",
      href: prefix + "/radar#signal-" + item.id,
      topic: item.domain,
      tags: item.tags || [],
    })),
  );
  // Resolve the changing signal hash only during a title search. Nothing in
  // the rendered page needs a new search URL when only this feed changes.
  fs.writeFileSync(
    path.join(app, "public", radarSearchManifest(locale)),
    JSON.stringify({ url: radarSearchUrl, total: items.length }),
  );
  return {
    searchUrl: write(search),
    sectionSearchUrl: write(sections),
    radarSearchUrl,
  };
}
