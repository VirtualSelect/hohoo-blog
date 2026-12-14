import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { pruneGeneratedAssets } from "../scripts/prune-generated-assets.mjs";

function fixture(t) {
  const app = fs.mkdtempSync(path.join(os.tmpdir(), "hohoo-generated-assets-"));
  t.after(() => {
    const resolved = path.resolve(app);
    assert.equal(path.dirname(resolved), path.resolve(os.tmpdir()));
    assert.ok(path.basename(resolved).startsWith("hohoo-generated-assets-"));
    fs.rmSync(resolved, { recursive: true, force: true });
  });
  for (const dir of ["generated", "public/search", "public/radar-data"])
    fs.mkdirSync(path.join(app, dir), { recursive: true });
  const current = [];
  for (const locale of ["zh-CN", "zh-TW", "en"]) {
    const searchUrl = `/search/${locale}-${"a".repeat(16)}.json`;
    const sectionSearchUrl = `/search/${locale}-${"e".repeat(16)}.json`;
    const chunk = `/radar-data/${locale}-${"b".repeat(16)}.json`;
    const indexUrl = `/radar-data/${locale}-${"f".repeat(16)}.json`;
    fs.writeFileSync(
      path.join(app, "generated", `${locale}.json`),
      JSON.stringify({
        searchUrl,
        sectionSearchUrl,
        radarArchive: { chunks: [chunk], indexUrl },
      }),
    );
    for (const url of [searchUrl, sectionSearchUrl, chunk, indexUrl]) {
      const file = path.join(app, "public", url.slice(1));
      fs.writeFileSync(file, "[1]");
      current.push(file);
    }
  }
  const stale = path.join(app, "public/search", `en-${"c".repeat(16)}.json`);
  fs.writeFileSync(stale, "old");
  return { app, stale, current };
}

test("prunes only unreferenced hash indexes and preserves current/custom assets", (t) => {
  const f = fixture(t);
  const custom = path.join(f.app, "public/search", "manual.json");
  const directory = path.join(
    f.app,
    "public/search",
    `en-${"d".repeat(16)}.json`,
  );
  fs.writeFileSync(custom, "keep");
  fs.mkdirSync(directory);
  assert.deepEqual(pruneGeneratedAssets(f.app), { files: 1, bytes: 3 });
  assert.equal(fs.existsSync(f.stale), false);
  for (const file of f.current)
    assert.equal(fs.readFileSync(file, "utf8"), "[1]");
  assert.equal(fs.readFileSync(custom, "utf8"), "keep");
  assert.ok(fs.statSync(directory).isDirectory());
  assert.deepEqual(pruneGeneratedAssets(f.app), { files: 0, bytes: 0 });
});

test("missing locale manifest aborts before removing any file", (t) => {
  const f = fixture(t);
  fs.unlinkSync(path.join(f.app, "generated", "en.json"));
  assert.throws(() => pruneGeneratedAssets(f.app), /ENOENT/);
  assert.ok(fs.existsSync(f.stale));
});

test("keeps radar search and reading archives, validating the search pointer first", (t) => {
  const f = fixture(t);
  const file = path.join(f.app, "generated", "en.json");
  const data = JSON.parse(fs.readFileSync(file, "utf8"));
  data.radarSearchUrl = `/search/en-${"1".repeat(16)}.json`;
  data.radarArchive.total = 1;
  data.radarArchive.readingIndexUrl = `/radar-data/en-${"2".repeat(16)}.json`;
  data.radarArchive.readingChunks = [`/radar-data/en-${"3".repeat(16)}.json`];
  fs.writeFileSync(file, JSON.stringify(data));
  const current = [
    data.radarSearchUrl,
    data.radarArchive.readingIndexUrl,
    ...data.radarArchive.readingChunks,
  ].map((url) => path.join(f.app, "public", url));
  for (const name of current) fs.writeFileSync(name, "[1]");
  const pointer = path.join(f.app, "public/search/en-radar.json");
  fs.writeFileSync(pointer, JSON.stringify({ url: data.searchUrl, total: 1 }));
  assert.throws(() => pruneGeneratedAssets(f.app), /Stale radar search/);
  assert.ok(fs.existsSync(f.stale));
  fs.writeFileSync(
    pointer,
    JSON.stringify({ url: data.radarSearchUrl, total: 1 }),
  );
  assert.deepEqual(pruneGeneratedAssets(f.app), { files: 1, bytes: 3 });
  for (const name of [...current, pointer]) assert.ok(fs.existsSync(name));
});

test("one shared RSS text asset survives all locales while obsolete text is pruned", (t) => {
  const f = fixture(t);
  const directory = path.join(f.app, "public/radar-content");
  fs.mkdirSync(directory);
  const current = `/radar-content/${"a".repeat(20)}-${"b".repeat(16)}.json`;
  const stale = path.join(
    directory,
    `${"a".repeat(20)}-${"c".repeat(16)}.json`,
  );
  fs.writeFileSync(path.join(f.app, "public", current.slice(1)), "body");
  fs.writeFileSync(stale, "old body");
  for (const locale of ["zh-CN", "zh-TW", "en"]) {
    const file = path.join(f.app, "generated", `${locale}.json`);
    const manifest = JSON.parse(fs.readFileSync(file, "utf8"));
    manifest.radarArchive.contentAssets = [current];
    fs.writeFileSync(file, JSON.stringify(manifest));
  }
  assert.deepEqual(pruneGeneratedAssets(f.app), { files: 2, bytes: 11 });
  assert.equal(fs.existsSync(stale), false);
  assert.equal(
    fs.readFileSync(path.join(f.app, "public", current.slice(1)), "utf8"),
    "body",
  );
});

test("invalid references abort without touching stale or current files", (t) => {
  const f = fixture(t);
  fs.writeFileSync(
    path.join(f.app, "generated", "en.json"),
    JSON.stringify({
      searchUrl: "/search/../../outside.json",
      radarArchive: { chunks: [] },
    }),
  );
  assert.throws(
    () => pruneGeneratedAssets(f.app),
    /Invalid generated asset reference/,
  );
  assert.ok(fs.existsSync(f.stale));
  for (const file of f.current) assert.ok(fs.existsSync(file));
});

test("linked asset directories cannot redirect cleanup outside public", (t) => {
  const f = fixture(t);
  const original = path.join(f.app, "public/search");
  const linked = path.join(f.app, "preserved-search");
  fs.renameSync(original, linked);
  fs.symlinkSync(
    linked,
    original,
    process.platform === "win32" ? "junction" : "dir",
  );
  assert.throws(() => pruneGeneratedAssets(f.app), /Refusing to prune/);
  assert.ok(fs.existsSync(path.join(linked, path.basename(f.stale))));
});
