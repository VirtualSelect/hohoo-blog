import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {
  clientGlobalData,
  clientMessages,
  pageGlobalData,
  pageSignals,
} from "../lib/client-content.ts";
import { writingEntries } from "../../../src/utils/localization.cjs";
import { isoWeek } from "../../../src/utils/radar.cjs";
import { localizedNews } from "../../../src/utils/news-locale.mjs";
import { readSavedSignals } from "../lib/reading-archive.mjs";

const read = (file) =>
  JSON.parse(fs.readFileSync(new URL(file, import.meta.url), "utf8"));

test("shared dictionary preserves translations for article and radar controls in each locale", () => {
  const shared = read("../generated/client-messages.json");
  assert(Buffer.byteLength(JSON.stringify(shared)) < 30000);
  for (const locale of ["zh-CN", "en", "zh-TW"]) {
    const original = read(`../../../i18n/${locale}/code.json`);
    const messages = shared[locale];
    assert.deepEqual(messages, clientMessages(original));
    for (const [key, value] of Object.entries(original)) {
      if (
        /^(ui|status|translation|writing|reading|label)\./.test(key) ||
        key === "journey.roadmapLabel"
      )
        assert.equal(messages[key].message, value.message, key);
    }
    for (const component of [
      "ReadingActions.js",
      "DocReadingContext.js",
      "AstraParticleHero/index.jsx",
    ]) {
      const actions = fs.readFileSync(
        new URL("../../../src/components/" + component, import.meta.url),
        "utf8",
      );
      for (const [, key] of actions.matchAll(/\bid:\s*["']([^"']+)["']/g))
        assert.equal(messages[key]?.message, original[key]?.message, key);
    }
    assert.equal(messages["journey.virtual.title"], undefined);
    assert.ok(original["journey.virtual.title"]?.message);
  }
});

test("radar and weekly context keeps search suggestions and linked research, not unrelated catalogues", () => {
  for (const locale of ["zh-CN", "en", "zh-TW"]) {
    const data = read(`../generated/${locale}.json`);
    for (const route of [
      "radar",
      "radar/weekly",
      "radar/weekly/2026-W44",
      ...data.globalData["content-index"].entries
        .filter((e) => e.type === "radar-digest")
        .map((e) => e.href.replace(/^\/(en|zh-TW)(?=\/)/, "").slice(1)),
    ]) {
      const full = clientGlobalData(data.globalData, locale, route);
      const linked = full["content-index"].entries.at(-1);
      const scoped = pageGlobalData(data.globalData, locale, route, null, [
        { id: "fixture", related: [linked.id] },
      ]);
      assert.deepEqual(
        writingEntries(scoped["content-index"].entries).slice(0, 3),
        writingEntries(full["content-index"].entries).slice(0, 3),
      );
      assert.deepEqual(
        scoped["content-index"].entries.find((e) => e.id === linked.id),
        linked,
      );
      assert.deepEqual(scoped["learning-index"].entries, []);
      const current = full["content-index"].entries.find(
        (e) =>
          e.href === (locale === "zh-CN" ? "" : "/" + locale) + "/" + route,
      );
      if (current)
        assert.deepEqual(
          pageGlobalData(data.globalData, locale, route, null)[
            "content-index"
          ].entries.find((e) => e.id === current.id),
          current,
        );
      assert.deepEqual(scoped["radar-pages"].preview, []);
      assert.ok(
        JSON.stringify(scoped).length < JSON.stringify(full).length * 0.2,
      );
    }
    assert.deepEqual(
      [...data.radarArchive.weeks].sort(),
      [...new Set(data.items.map((i) => isoWeek(i.publishedAt)))].sort(),
    );
  }
});

test("daily search suggestions retain their order, labels, summaries and links", () => {
  for (const locale of ["zh-CN", "en", "zh-TW"]) {
    const { globalData } = read(`../generated/${locale}.json`);
    const daily = pageGlobalData(
      globalData,
      locale,
      "news/daily/2026-09-20",
      null,
    );
    const visible = ({ id, type, articleKind, title, description, href }) => ({
      id,
      type,
      articleKind,
      title,
      description,
      href,
    });
    assert.deepEqual(
      writingEntries(daily["content-index"].entries).map(visible),
      writingEntries(globalData["content-index"].entries)
        .slice(0, 3)
        .map(visible),
    );
  }
});

test("reading loads saved pre-cluster IDs on demand while topics keep their three records", async () => {
  const raw = read("../../../data/news/items.json");
  for (const locale of ["zh-CN", "en", "zh-TW"]) {
    const data = read(`../generated/${locale}.json`);
    assert.deepEqual(pageSignals(data.dailyItems, "reading"), []);
    const requests = [];
    const load = (ids) =>
      readSavedSignals(
        data.radarArchive.readingIndexUrl,
        locale,
        ids,
        undefined,
        async (url) => {
          requests.push(url);
          return { ok: true, json: async () => read("../public" + url) };
        },
      );
    assert.deepEqual(await load(["paper:test", "note:test"]), []);
    assert.deepEqual(requests, []);
    const oldest = data.items.at(-1).id;
    assert.equal((await load([oldest]))[0].id, oldest);
    assert.deepEqual(requests, [
      data.radarArchive.readingIndexUrl,
      data.radarArchive.chunks.at(-1),
    ]);
    const reading = await load(raw.map((row) => row.id));
    assert.equal(reading.length, raw.length);
    for (const source of raw) {
      const item = reading.find((row) => row.id === source.id);
      assert.deepEqual(
        localizedNews(item, locale),
        localizedNews(source, locale),
      );
      assert.equal(item.category, source.category);
      assert.equal(item.feedContent, undefined);
      if (!data.items.some((row) => row.id === source.id)) {
        assert.equal(item.daily, source.collectedAt.slice(0, 10));
        assert(data.routes.includes("news/daily/" + item.daily));
      }
    }
    for (const category of ["ai-apps", "llm", "embodied-ai"]) {
      const expected = raw
        .filter((i) => i.category === category)
        .sort((a, b) => b.publishedAt.localeCompare(a.publishedAt))
        .slice(0, 3);
      const actual = pageSignals(data.dailyItems, "docs/" + category);
      assert.deepEqual(
        actual.map((i) => i.id),
        expected.map((i) => i.id),
      );
      for (const [index, item] of actual.entries())
        assert.deepEqual(
          localizedNews(item, locale),
          localizedNews(expected[index], locale),
        );
    }
  }
});

test("browser modules cannot import the raw archive containing full RSS text", () => {
  const roots = [
    "../components/",
    "../runtime/",
    "../../../src/components/",
    "../../../src/pages/",
  ];
  function inspect(directory) {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      const file = new URL(entry.name, directory);
      if (entry.isDirectory()) inspect(new URL(entry.name + "/", directory));
      else if (/\.[jt]sx?$/.test(entry.name))
        assert.ok(
          !/\b(?:from\s*|require\(\s*)["'][^"']*\/data\/news\/items\.json["']/.test(
            fs.readFileSync(file, "utf8"),
          ),
          file.href,
        );
    }
  }
  for (const root of roots) inspect(new URL(root, import.meta.url));
});
