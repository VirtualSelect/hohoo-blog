import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { selectedHomeArticle } from "../lib/home-selection.mjs";
import { pageGlobalData, pageSignals } from "../lib/client-content.ts";
import { profileWorks, profileMetadata, postcardId } from "../lib/profile.ts";
import { writingEntries } from "../../../src/utils/localization.cjs";
import { searchEntries } from "../../../src/utils/search.mjs";

const read = (file) =>
  JSON.parse(fs.readFileSync(new URL(file, import.meta.url), "utf8"));

test("profile status names remain localized without importing the full UI dictionary", () => {
  const labels = read("../generated/status-labels.json");
  assert.ok(Buffer.byteLength(JSON.stringify(labels)) < 1500);
  for (const [locale, live, building, completed, experiment, running] of [
    ["zh-CN", "已上线", "构建中", "已完成", "实验中", "实验中"],
    ["en", "Live", "Building", "Completed", "Experiment", "Running"],
    ["zh-TW", "已上線", "開發中", "已完成", "實驗中", "實驗中"],
  ]) {
    const words = labels[locale];
    assert.deepEqual(
      [
        words.production,
        words.building,
        words.completed,
        words.experiment,
        words.running,
      ],
      [live, building, completed, experiment, running],
    );
    assert.equal(words.planning, words.planned);
  }
});

for (const locale of ["zh-CN", "en", "zh-TW"]) {
  test(`${locale}: profile is a searchable page, not a new article or radar item`, () => {
    const data = read(`../generated/${locale}.json`);
    const prefix = locale === "zh-CN" ? "" : "/" + locale;
    const home = prefix || "/";
    assert.ok(data.routes.includes(""));
    assert.ok(data.routes.includes("explore"));
    assert.ok(!data.routes.includes("hohoo"));
    const search = read("../public" + data.searchUrl);
    const profiles = searchEntries(search, "Hohoo")
      .slice(0, 18)
      .filter((e) => e.type === "profile");
    assert.equal(profiles.length, 1);
    assert.equal(profiles[0].href, home);
    assert.equal(profiles[0].title, profileMetadata[locale].title);
    assert.equal(profiles[0].description, profileMetadata[locale].description);
    assert.ok(
      !data.globalData["content-index"].activity.some((e) => e.href === home),
    );
    const blog = pageGlobalData(data.globalData, locale, "explore", null);
    const all = data.globalData["content-index"].entries;
    const shown = blog["content-index"].entries;
    assert.ok(shown.length <= 9);
    assert.deepEqual(blog["content-index"].activity, []);
    assert.deepEqual(blog["learning-index"].entries, []);
    for (const domain of ["ai-apps", "llm", "embodied-ai", "rag"]) {
      assert.equal(
        selectedHomeArticle(shown, domain)?.id,
        selectedHomeArticle(all, domain)?.id,
      );
    }
    for (const type of ["project", "lab"]) {
      assert.equal(
        shown.find((e) => e.type === type)?.id,
        all.find((e) => e.type === type)?.id,
      );
    }
    const scoped = pageGlobalData(data.globalData, locale, "", null);
    const list = scoped["content-index"].entries;
    const latest = writingEntries(data.globalData["content-index"].entries)
      .slice(0, 3)
      .map((e) => e.id);
    assert.deepEqual(
      writingEntries(shown)
        .slice(0, 3)
        .map((e) => e.id),
      latest,
    );
    for (const { stepId, permalink } of data.globalData["learning-index"]
      .entries) {
      assert.equal(scoped.resumeLinks[stepId], permalink);
      assert.ok(permalink.startsWith(prefix + "/docs/"));
    }
    const expectedIds = new Set([
      postcardId,
      ...latest,
      ...profileWorks.flatMap((w) => [w.projectId, w.articleId]),
    ]);
    assert.deepEqual(new Set(list.map((e) => e.id)), expectedIds);
    assert.deepEqual(
      writingEntries(list)
        .slice(0, 3)
        .map((e) => e.id),
      latest,
    );
    assert.deepEqual(scoped["content-index"].activity, []);
    assert.deepEqual(scoped["learning-index"].entries, []);
    assert.deepEqual(pageSignals(data.items, ""), []);
    assert.equal(list.find((e) => e.id === postcardId).date, "2024-07-11");
    for (const { projectId, articleId } of profileWorks) {
      const project = list.find((e) => e.id === projectId);
      const article = list.find((e) => e.id === articleId);
      assert.notEqual(project.status, "archived");
      assert.equal(article.status, "published");
      assert.notEqual(article.translationStatus, "MISSING");
      for (const e of [project, article]) {
        assert.ok(e.href.startsWith(prefix + "/"));
        assert.ok(data.routes.includes(e.href.slice(prefix.length + 1)));
      }
      const doc = data.documents.find(
        (d) => "doc:" + d.metadata.id === articleId,
      );
      assert.ok(doc.frontMatter.related.includes(projectId));
      const entry = pageGlobalData(data.globalData, locale, doc.route, doc)[
        "content-index"
      ].entries.find((e) => e.id === projectId);
      assert.equal(entry.href, project.href);
    }
  });
}
