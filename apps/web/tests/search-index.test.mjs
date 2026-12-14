import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { writeSearchIndexes } from "../lib/search-index-build.mjs";
import { loadTitleIndex, radarSearchManifest } from "../lib/search-index.mjs";
import {
  searchEntries,
  titleSearchSources,
} from "../../../src/utils/search.mjs";

test("title scope skips empty searches and distinguishes radar digests from signals", () => {
  assert.deepEqual(titleSearchSources("   "), { site: false, radar: false });
  assert.deepEqual(titleSearchSources("TYPE:radar topic:models"), {
    site: false,
    radar: true,
  });
  assert.deepEqual(titleSearchSources("type:radar-digest"), {
    site: true,
    radar: false,
  });
  for (const q of ["type:doc type:radar", "AI", "topic:embodied"])
    assert.deepEqual(titleSearchSources(q), { site: true, radar: true });
});

for (const locale of ["zh-CN", "zh-TW", "en"]) {
  test(`${locale}: both generated indexes load with all published signals in order`, async () => {
    const data = JSON.parse(
      fs.readFileSync(new URL(`../generated/${locale}.json`, import.meta.url)),
    );
    const read = (url) =>
      new Response(
        fs.readFileSync(new URL("../public" + url, import.meta.url)),
      );
    const site = await loadTitleIndex(locale, data.searchUrl, undefined, read);
    const radar = await loadTitleIndex(locale, undefined, undefined, read);
    assert.deepEqual(site, data.search);
    assert(site.every((entry) => entry.type !== "radar"));
    assert.deepEqual(
      radar.map(({ id, title, description }) => [id, title, description]),
      data.items.map(({ id, title, summary }) => [id, title, summary]),
    );
  });

  test(`${locale}: new signals leave site and passage hashes stable and retain search order`, async (t) => {
    const app = fs.mkdtempSync(path.join(os.tmpdir(), "hh-search-"));
    t.after(() => fs.rmSync(app, { recursive: true, force: true }));
    const prefix = locale === "zh-CN" ? "" : "/" + locale;
    const site = [
      {
        id: "x",
        type: "doc",
        title: "AI",
        href: prefix + "/docs/test",
        description: "Title",
        tags: [],
      },
    ];
    const item = {
      id: "1".repeat(20),
      title: "AI",
      domain: "models",
      summary: "Text",
    };
    const items = [{ ...item, id: "2".repeat(20) }, item];
    const a = writeSearchIndexes(app, locale, site, [], [item]);
    const b = writeSearchIndexes(app, locale, site, [], items);
    assert.equal(a.searchUrl, b.searchUrl);
    assert.equal(a.sectionSearchUrl, b.sectionSearchUrl);
    assert.notEqual(a.radarSearchUrl, b.radarSearchUrl);
    const calls = [];
    const signal = new AbortController().signal;
    function request(url, options) {
      assert.equal(options.signal, signal);
      calls.push([url, options.cache]);
      return new Response(fs.readFileSync(path.join(app, "public", url)));
    }
    const original = await loadTitleIndex(locale, b.searchUrl, signal, request);
    const radar = await loadTitleIndex(locale, undefined, signal, request);
    assert.deepEqual(calls, [
      [b.searchUrl, "default"],
      [radarSearchManifest(locale), "no-cache"],
      [b.radarSearchUrl, "default"],
    ]);
    assert.deepEqual(original, site);
    assert.deepEqual(
      searchEntries([...original, ...radar], "AI").map((x) => x.id),
      ["x", items[0].id, item.id],
    );
    assert.deepEqual(
      searchEntries(radar, "type:radar Text").map((x) => x.href),
      items.map((x) => prefix + "/radar#signal-" + x.id),
    );
  });
}

test("malformed radar pointers and incomplete or unsafe results fail independently", async () => {
  const locale = "en";
  const url = "/search/en-1234567890abcdef.json";
  const row = {
    id: "1".repeat(20),
    title: "AI",
    description: "",
    href: "/en/radar#signal-" + "1".repeat(20),
    type: "radar",
    tags: [],
  };
  const load = (pointer, rows) =>
    loadTitleIndex(locale, undefined, undefined, (href) => {
      if (href === radarSearchManifest(locale)) return Response.json(pointer);
      assert.equal(href, url);
      return Response.json(rows);
    });
  for (const wrong of ["//external.invalid/x", url.replace("/en-", "/zh-CN-")])
    await assert.rejects(
      load({ url: wrong, total: 1 }, [row]),
      /Invalid radar search manifest/,
    );
  for (const rows of [
    [],
    [{ ...row, href: "//external.invalid/x" }],
    [{ ...row, tags: "x" }],
  ])
    await assert.rejects(
      load({ url, total: 1 }, rows),
      /Invalid title search index/,
    );
  await assert.rejects(
    load({ url, total: 2 }, [row, row]),
    /Invalid title search index/,
  );
  await assert.rejects(
    loadTitleIndex(
      locale,
      undefined,
      undefined,
      () => new Response("", { status: 503 }),
    ),
    /unavailable/,
  );
  assert.deepEqual(await load({ url, total: 1 }, [row]), [row]);
});
