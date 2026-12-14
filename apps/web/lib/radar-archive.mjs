import { deskSignals } from "./radar-desk.mjs";
import { milestoneType } from "./radar-flow.mjs";
import { isoWeek } from "../../../src/utils/radar.cjs";

export const firstPageSize = 12;
export const chunkSize = 24;

// Preserve the exact published order, including items with equal timestamps.
// Only free text requires inspecting summaries and translated search fields.
export function archiveParts(items) {
  // The input is in descending publication order. Fill from the oldest end
  // of each UTC week so a new headline doesn't shift every historical file.
  const parts = [];
  let week;
  for (let i = items.length - 1; i >= firstPageSize; i--) {
    const current = isoWeek(items[i].publishedAt);
    if (current !== week || parts.at(-1).length === chunkSize) {
      parts.push([]);
      week = current;
    }
    parts.at(-1).push(items[i]);
  }
  return parts.reverse().map((rows) => rows.reverse());
}

export function archiveIndex(items, parts = archiveParts(items)) {
  const numbers = parts.flatMap((rows, part) => rows.map(() => part));
  return items.map((item, i) => ({
    id: item.id,
    domain: item.domain,
    sourceId: item.sourceId,
    milestone: milestoneType(item),
    part: numbers[i - firstPageSize] ?? -1,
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
  if (url === archive.indexUrl) {
    let offset = firstPageSize;
    for (const [part, size] of archive.sizes.entries()) {
      if (!Number.isInteger(size) || size < 1 || size > chunkSize) return false;
      for (let i = 0; i < size; i++)
        if (rows[offset++]?.part !== part) return false;
    }
    return (
      archive.sizes.length === archive.chunks.length &&
      offset === Math.max(firstPageSize, archive.total) &&
      rows.length === archive.total &&
      initial.every((item, i) => item.id === rows[i]?.id) &&
      new Set(rows.map((row) => row.id)).size === archive.total &&
      rows.slice(0, firstPageSize).every((row) => row.part === -1)
    );
  }
  const part = archive.chunks.indexOf(url);
  if (part < 0) return false;
  const offset =
    firstPageSize + archive.sizes.slice(0, part).reduce((sum, n) => sum + n, 0);
  return (
    rows.length === archive.sizes[part] &&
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
