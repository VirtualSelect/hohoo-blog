import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  archiveIndex,
  archiveParts,
  archiveView,
  validArchiveFile,
  firstPageSize,
  chunkSize,
} from "../lib/radar-archive.mjs";
import {
  adjacentSignal,
  milestoneType,
  readRadarSection,
} from "../lib/radar-flow.mjs";
import { deskSignals } from "../lib/radar-desk.mjs";

const read = (path) =>
  JSON.parse(fs.readFileSync(new URL(path, import.meta.url), "utf8"));
const practiceIds = new Set(
  read("../../../data/radar-practice.json").map((row) => row.signalId),
);
const defaults = {
  query: "",
  source: "all",
  domain: "all",
  order: "latest",
  inbox: "all",
};

for (const locale of ["zh-CN", "zh-TW", "en"]) {
  const { items, radarArchive: archive } = read(
    "../generated/" + locale + ".json",
  );
  const initial = items.slice(0, firstPageSize);
  const files = Object.fromEntries(
    [archive.indexUrl, ...archive.chunks].map((url) => [
      url,
      read("../public" + url),
    ]),
  );
  const indexed = { [archive.indexUrl]: files[archive.indexUrl] };
  const reading = {
    read: [items[2].id],
    saved: [items.at(-1).id, items[2].id],
  };
  function view(
    cache,
    updates = {},
    collection = "news",
    selectedId = null,
    limit = firstPageSize,
  ) {
    return archiveView(initial, archive, cache, {
      filters: { ...defaults, ...updates },
      reading,
      collection,
      practiceIds,
      selectedId,
      limit,
      active: Object.keys(updates).length > 0,
    });
  }

  test(
    locale +
      " archive index and chunk validation preserve every signal in order",
    () => {
      assert.deepEqual(indexed[archive.indexUrl], archiveIndex(items));
      for (const [url, value] of Object.entries(files)) {
        assert(
          validArchiveFile(
            value,
            url,
            archive,
            initial,
            files[archive.indexUrl],
          ),
        );
        if (value.length > 1)
          assert(
            !validArchiveFile(
              value.toReversed(),
              url,
              archive,
              initial,
              files[archive.indexUrl],
            ),
          );
        assert(!validArchiveFile(value.slice(1), url, archive));
        assert(!validArchiveFile([null, ...value.slice(1)], url, archive));
      }
      assert.deepEqual(view({}).missing, []);
      assert.deepEqual(view({}).visible, initial);
      assert.deepEqual(view({}, {}, "news", items[0].id).missing, []);
      assert.deepEqual(
        view(indexed, {}, "news", null, firstPageSize * 2).visible,
        initial,
      );
    },
  );

  test(
    locale +
      " a deep link reads one shard, preserves ordinal and crosses both boundaries",
    () => {
      const previous = items[firstPageSize + archive.sizes[0] - 1];
      const current = items[firstPageSize + archive.sizes[0]];
      const here = (cache) => view(cache, {}, "news", current.id);
      assert.deepEqual(here({}).missing, [archive.indexUrl]);
      assert.deepEqual(here(indexed).missing, [archive.chunks[1]]);
      const cache = {
        ...indexed,
        [archive.chunks[1]]: files[archive.chunks[1]],
      };
      const opened = here(cache);
      assert.deepEqual(opened.missing, []);
      assert.deepEqual(opened.selected, current);
      assert.equal(
        adjacentSignal(opened.filtered, current.id, -1).id,
        previous.id,
      );
      assert.equal(
        adjacentSignal(opened.filtered, previous.id, 1).id,
        current.id,
      );
      assert.deepEqual(view(cache, {}, "news", previous.id).missing, [
        archive.chunks[0],
      ]);
      assert.deepEqual(view(cache).visible, initial);
      const unknown = view(indexed, {}, "news", "f".repeat(20));
      assert(!unknown.selected);
      assert.deepEqual(unknown.missing, []);
      const outside = view(cache, { inbox: "saved" }, "news", current.id);
      assert.deepEqual(outside.selected, current);
      assert(!outside.filtered.some((row) => row.id === current.id));
    },
  );

  test(
    locale +
      " practice, milestones, reading states and search match a full scan after switching filters",
    () => {
      const cache = { ...indexed };
      assert.equal(readRadarSection("?section=practice"), "practice");
      for (const [collection, filters] of [
        ["practice", {}],
        ["milestones", {}],
        [
          "news",
          { domain: items.at(-1).domain, inbox: "unread", order: "oldest" },
        ],
        ["news", { inbox: "saved" }],
        ["practice", { source: "missing" }],
        ["news", { query: "OpenRouter" }],
        ["news", { query: "no-result-for-this-unmatched-probe" }],
        ["milestones", { query: "模型" }],
        ["practice", {}],
      ]) {
        let expected = deskSignals(items, { ...defaults, ...filters }, reading);
        if (collection === "milestones")
          expected = expected.filter(milestoneType);
        if (collection === "practice")
          expected = expected.filter((row) => practiceIds.has(row.id));
        const before = view(cache, filters, collection);
        for (const url of before.missing) {
          assert(archive.chunks.includes(url));
          assert(!cache[url]);
          cache[url] = files[url];
        }
        const after = view(cache, filters, collection);
        assert.deepEqual(after.missing, []);
        assert.equal(after.resultCount, expected.length);
        assert.deepEqual(after.visible, expected.slice(0, firstPageSize));
      }
    },
  );
}

test("a new signal leaves older weeks and full historical shards unchanged", () => {
  const items = Array.from({ length: 100 }, (_, id) => ({
    id,
    publishedAt: new Date(
      Date.UTC(2026, 11, 14) - id * 3600000 * 3,
    ).toISOString(),
  }));
  const parts = archiveParts(items);
  const updated = archiveParts([
    { id: 100, publishedAt: "2026-12-15T01:00:00Z" },
    ...items,
  ]);
  assert(parts.length > 3);
  assert.deepEqual(parts.flat(), items.slice(firstPageSize));
  assert(parts.every((rows) => rows.length <= chunkSize));
  assert.deepEqual(updated.slice(1 - parts.length), parts.slice(1));
  assert.deepEqual(archiveParts(items.slice(0, firstPageSize)), []);
});
