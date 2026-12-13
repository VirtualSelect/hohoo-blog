import { deskSignals } from "./radar-desk.mjs";
import { milestoneType } from "./radar-flow.mjs";

export const firstPageSize = 12;
export const chunkSize = 24;

// Preserve the exact published order, including items with equal timestamps.
// Only free text requires inspecting summaries and translated search fields.
export function archiveIndex(items) {
  return items.map((item, i) => ({
    id: item.id,
    domain: item.domain,
    sourceId: item.sourceId,
    milestone: milestoneType(item),
    part: Math.floor((i - firstPageSize) / chunkSize),
  }));
}

export function validArchiveFile(rows, url, archive, initial = [], index) {
  if (
    !Array.isArray(rows) ||
    rows.some(
      (row) => typeof row?.id !== "string" || !/^[0-9a-f]{20}$/.test(row.id),
    )
  )
    return false;
  if (url === archive.indexUrl)
    return (
      rows.length === archive.total &&
      initial.every((item, i) => item.id === rows[i]?.id) &&
      new Set(rows.map((row) => row.id)).size === archive.total &&
      rows.every(
        (row, i) => row.part === Math.floor((i - firstPageSize) / chunkSize),
      )
    );
  const offset = firstPageSize + archive.chunks.indexOf(url) * chunkSize;
  return (
    rows.length === Math.min(archive.total - offset, chunkSize) &&
    rows.every(
      (row, i) =>
        row.publishedAt && (!index || index[offset + i]?.id === row.id),
    )
  );
}

// Only full signals may enter the rendered feed. The lightweight rows also
// cover unseen neighbours so J/K never jumps across an unloaded chunk.
export function archiveView(
  initial,
  archive,
  files,
  { filters, reading, collection, practiceIds, selectedId, limit, active },
) {
  const index = files[archive.indexUrl];
  const records = [
    ...initial,
    ...archive.chunks.flatMap((url) => files[url] || []),
  ];
  const byId = new Map(records.map((record) => [record.id, record]));
  const missing = new Set();
  const scoped = active || collection !== "news";
  const needsArchive =
    scoped ||
    limit > initial.length ||
    (selectedId && !initial.slice(0, -1).some((row) => row.id === selectedId));
  const fullText = Boolean(filters.query.trim());
  const complete = records.length === archive.total;
  if (!complete && needsArchive) {
    if (fullText || !archive.indexUrl) {
      for (const url of archive.chunks) if (!files[url]) missing.add(url);
    } else if (!index) missing.add(archive.indexUrl);
  }
  const rows = fullText || !index ? records : index;
  let filtered = deskSignals(rows, filters, reading);
  if (collection === "milestones")
    filtered = filtered.filter((row) =>
      rows === index ? row.milestone : milestoneType(row),
    );
  if (collection === "practice")
    filtered = filtered.filter((row) => practiceIds.has(row.id));
  const visible = [];
  const wanted = selectedId
    ? rows.filter((row) => row.id === selectedId)
    : filtered.slice(0, limit);
  for (const row of wanted) {
    if (!byId.has(row.id)) missing.add(archive.chunks[row.part]);
    else if (!selectedId && (!missing.size || (!scoped && !index)))
      visible.push(byId.get(row.id));
  }
  return {
    selected: byId.get(selectedId),
    filtered,
    visible,
    resultCount: scoped ? filtered.length : archive.total,
    missing: [...missing],
  };
}
