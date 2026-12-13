import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { locales } from "../lib/site-types.ts";
import { isIndexable, pageMetadata } from "../lib/page-metadata.ts";
import { localizedPath } from "../lib/navigation.ts";

const read = (path) =>
  JSON.parse(fs.readFileSync(new URL(path, import.meta.url), "utf8"));
const data = new Map(
  locales.map((locale) => [locale, read(`../generated/${locale}.json`)]),
);
const getContent = (locale) => data.get(locale);

for (const locale of locales) {
  const messages = read(`../../../i18n/${locale}/code.json`);
  const metadata = (route) => pageMetadata(locale, route, getContent, messages);

  test(`${locale}: page metadata identifies content and links to available translations`, () => {
    for (const route of getContent(locale).routes) {
      const { openGraph, twitter, alternates, robots, title, description } =
        metadata(route);
      const text = typeof title === "string" ? title : title.absolute;
      assert.ok(
        text.trim() && text !== route && text !== "Hohoo's AI Lab",
        route,
      );
      assert.ok(description.trim(), route);
      if (locale === "zh-TW")
        assert.doesNotMatch(description, /AI 学习笔记、项目和可复现实验/);
      if (route === "" || route === "about") {
        assert.match(description, /AI/);
        assert.doesNotMatch(
          [text, description, openGraph.images[0].alt].join(" "),
          /java/i,
        );
      }
      assert.equal(openGraph.title, text);
      assert.equal(openGraph.description, description);
      assert.equal(openGraph.url, alternates.canonical);
      assert.equal(twitter.title, text);
      assert.equal(twitter.description, description);
      assert.equal(twitter.images[0], openGraph.images[0].url);
      assert.equal(
        alternates.languages["x-default"],
        localizedPath("zh-CN", route),
      );
      for (const language of locales) {
        const available = isIndexable(getContent(language), route);
        assert.equal(
          alternates.languages[language],
          available ? localizedPath(language, route) : undefined,
        );
      }
      const indexed = isIndexable(getContent(locale), route);
      assert.equal(robots?.index !== false, indexed);
      assert.equal(
        alternates.canonical,
        localizedPath(indexed ? locale : "zh-CN", route),
      );
    }
  });

  test(`${locale}: weekly pages, archives and language fallbacks have distinct metadata`, () => {
    const weekly = metadata("radar/weekly");
    const blog = ["blog", "blog/archive", "blog/tags", "blog/tags/blog"].map(
      (r) => metadata(r).title,
    );
    assert.equal(new Set(blog).size, blog.length);
    const week = getContent(locale).routes.find((r) =>
      r.startsWith("radar/weekly/"),
    );
    const digest = metadata(week);
    assert.notEqual(digest.title, weekly.title);
    assert.ok(digest.title.includes(week.split("/").pop()));
    assert.match(weekly.title, /週報|周报|weekly/);
    assert.match(metadata("about").description, /Hohoo/);
    assert.equal(metadata("journey").title, messages["journey.title"].message);
    const archive = getContent(locale).globalData["content-index"].entries.find(
      (e) => e.type === "radar-digest",
    );
    assert.equal(
      metadata(archive.href.slice(locale === "zh-CN" ? 1 : locale.length + 2))
        .description,
      archive.description,
    );
    const missing = getContent(locale).globalData[
      "content-index"
    ].entries.filter((e) => e.translationStatus === "MISSING");
    for (const entry of missing) {
      const route = entry.href.replace(/^\/(?:en|zh-TW)\//, "");
      assert.equal(metadata(route).robots.index, false);
      assert.equal(metadata(route).alternates.languages[locale], undefined);
    }
  });
}
