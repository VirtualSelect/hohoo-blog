// The saved list stays in this browser. Network requests use only public,
// language-specific URLs from the same deployment, never a list of saved IDs.
const isSignalId = (id) => typeof id === "string" && /^[0-9a-f]{20}$/.test(id);
export function savedSignalIds(saved) {
  return [...new Set(saved.filter(isSignalId))];
}

export async function readSavedSignals(
  indexUrl,
  locale,
  ids,
  signal,
  request = fetch,
) {
  const wanted = new Set(savedSignalIds(ids));
  if (!wanted.size) return [];
  if (!["zh-CN", "zh-TW", "en"].includes(locale))
    throw Error("Invalid reading locale");
  const file = new RegExp("^/radar-data/" + locale + "-[0-9a-f]{16}\\.json$");
  async function load(url) {
    if (typeof url !== "string" || !file.test(url))
      throw Error("Invalid reading archive URL");
    const response = await request(url, { signal });
    if (!response.ok) throw Error("Reading archive unavailable");
    const rows = await response.json();
    if (!Array.isArray(rows)) throw Error("Invalid reading archive");
    return rows;
  }
  const index = await load(indexUrl);
  const seen = new Set();
  const urls = new Set([indexUrl]);
  for (const part of index) {
    if (
      !Array.isArray(part?.ids) ||
      typeof part.url !== "string" ||
      !file.test(part.url) ||
      urls.has(part.url)
    )
      throw Error("Invalid reading index");
    urls.add(part.url);
    for (const id of part.ids) {
      if (!isSignalId(id) || seen.has(id)) throw Error("Invalid reading ID");
      seen.add(id);
    }
  }
  const selected = index.filter((part) =>
    part.ids.some((id) => wanted.has(id)),
  );
  // A stale bookmark or a failed shard must not hide unrelated saved items.
  // The caller compares the returned count with the requested IDs for retry.
  const chunks = await Promise.allSettled(
    selected.map(async ({ url, ids }) => {
      const rows = await load(url);
      if (
        rows.length !== ids.length ||
        rows.some(
          (item, i) =>
            item?.id !== ids[i] ||
            item.locale !== locale ||
            typeof item.title !== "string" ||
            typeof item.summary !== "string" ||
            (item.daily !== undefined &&
              (typeof item.daily !== "string" ||
                !/^\d{4}-\d{2}-\d{2}$/.test(item.daily))),
        )
      )
        throw Error("Mismatched reading archive");
      return rows.filter((row) => wanted.has(row.id));
    }),
  );
  return chunks.flatMap((chunk) =>
    chunk.status === "fulfilled" ? chunk.value : [],
  );
}
