import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import tracks from "../../../data/learning-paths.json" with { type: "json" };
import { writingEntries } from "../../../src/utils/localization.cjs";
import { clientGlobalData, pageGlobalData } from "../lib/client-content.ts";
import { coreSteps } from "../lib/reading-paths.mjs";

const directories = {
  projects: ["project"],
  labs: ["lab"],
  notes: ["note"],
  articles: [],
  build: ["lab", "project"],
  blog: ["blog"],
  "blog/archive": ["blog"],
  "blog/tags": ["blog"],
  "blog/tags/blog": ["blog"],
  reading: ["note", "doc", "blog"],
  changelog: ["note", "doc", "blog"],
  papers: [],
  now: [],
  subscribe: [],
  journey: [],
  "journey/virtual-lab": [],
  timeline: [],
};

for (const locale of ["zh-CN", "zh-TW", "en"]) {
  const { globalData } = JSON.parse(
    fs.readFileSync(new URL(`../generated/${locale}.json`, import.meta.url)),
  );
  const original = clientGlobalData(globalData, locale, "");
  const { entries, activity } = original["content-index"];
  const writing = writingEntries(entries);

  test(`${locale}: directories keep their full lists in order and search suggestions`, () => {
    for (const [route, types] of Object.entries(directories)) {
      const scoped = pageGlobalData(globalData, locale, route, null);
      const index = scoped["content-index"];
      const pool = ["articles", "build"].includes(route)
        ? writing
        : writing.slice(0, 3);
      assert.deepEqual(
        index.entries,
        entries.filter((e) => pool.includes(e) || types.includes(e.type)),
        route,
      );
      assert.deepEqual(
        index.activity,
        route === "timeline" ? activity : [],
        route,
      );
      assert.deepEqual(scoped["learning-index"].entries, [], route);
      assert.ok(
        Buffer.byteLength(JSON.stringify(scoped)) <
          Buffer.byteLength(JSON.stringify(original)) * 0.6,
        route,
      );
    }
  });

  test(`${locale}: both learning routes resolve every first lesson, prerequisite and evidence link`, () => {
    const needed = new Set(writing.slice(0, 3).map((e) => e.id));
    for (const track of tracks) needed.add("doc:" + coreSteps(track)[0].doc);
    for (const step of original["learning-index"].entries)
      for (const id of [...(step.prerequisites || []), ...(step.related || [])])
        needed.add(id);
    for (const route of ["learning", "research"]) {
      const scoped = pageGlobalData(globalData, locale, route, null);
      assert.deepEqual(scoped["learning-index"], original["learning-index"]);
      assert.deepEqual(
        scoped["content-index"].entries,
        entries.filter((entry) => needed.has(entry.id)),
      );
      assert.deepEqual(scoped["content-index"].activity, []);
    }
  });
}
