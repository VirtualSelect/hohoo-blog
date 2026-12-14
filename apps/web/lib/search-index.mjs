export function radarSearchManifest(locale) {
  return `/search/${locale}-radar.json`;
}

export function validRadarSearchManifest(manifest, locale) {
  return (
    Number.isSafeInteger(manifest?.total) &&
    manifest.total >= 0 &&
    typeof manifest.url === "string" &&
    new RegExp(`^/search/${locale}-[a-f0-9]{16}\\.json$`).test(manifest.url)
  );
}

function validEntry(row, prefix, radar) {
  if (
    typeof row?.id !== "string" ||
    typeof row.title !== "string" ||
    typeof row.description !== "string" ||
    typeof row.type !== "string" ||
    typeof row.href !== "string" ||
    !Array.isArray(row.tags) ||
    !row.tags.every((tag) => typeof tag === "string")
  )
    return false;
  if (radar)
    return (
      row.type === "radar" &&
      /^[0-9a-f]{20}$/.test(row.id) &&
      row.href === `${prefix}/radar#signal-${row.id}`
    );
  return (
    row.type !== "radar" &&
    !/^\/[/\\]/.test(row.href) &&
    (row.href.startsWith(prefix + "/") || (prefix && row.href === prefix))
  );
}

// A missing site URL selects the independently published radar index.
export async function loadTitleIndex(locale, siteUrl, signal, request = fetch) {
  async function read(url, cache = "default") {
    const response = await request(url, { signal, cache });
    if (!response.ok) throw new Error("Search unavailable");
    return response.json();
  }
  const manifest = siteUrl
    ? null
    : await read(radarSearchManifest(locale), "no-cache");
  if (!siteUrl && !validRadarSearchManifest(manifest, locale))
    throw new Error("Invalid radar search manifest");
  const rows = await read(siteUrl || manifest.url);
  const prefix = locale === "zh-CN" ? "" : "/" + locale;
  if (
    !Array.isArray(rows) ||
    (manifest && rows.length !== manifest.total) ||
    !rows.every((row) => validEntry(row, prefix, manifest)) ||
    new Set(rows.map((row) => row.id)).size !== rows.length
  )
    throw new Error("Invalid title search index");
  return rows;
}
