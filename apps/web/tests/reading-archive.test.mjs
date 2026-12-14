import assert from "node:assert/strict";
import test from "node:test";
import { readSavedSignals, savedSignalIds } from "../lib/reading-archive.mjs";

const url = (n) => "/radar-data/en-" + String(n).repeat(16) + ".json";
const row = (n) => ({
  id: String(n).repeat(20),
  locale: "en",
  title: "Signal " + n,
  summary: "Source excerpt",
});
const index = [1, 2, 3].map((n) => ({ url: url(n), ids: [row(n).id] }));

test("one stale bookmark or failed shard leaves other saves readable and can be retried", async () => {
  const ids = [row(1).id, "paper:1234.5678", row(1).id, row(2).id];
  assert.deepEqual(savedSignalIds(ids), [row(1).id, row(2).id]);
  const requests = [];
  const signal = new AbortController().signal;
  let broken = true;
  const load = (saved) =>
    readSavedSignals(url(0), "en", saved, signal, (path, opts) => {
      assert.equal(opts.signal, signal);
      requests.push(path);
      if (path === url(0)) return Response.json(index);
      if (path === url(1)) return Response.json([row(1)]);
      return broken
        ? new Response("", { status: 503 })
        : Response.json([row(2)]);
    });
  assert.deepEqual(await load(ids), [row(1)]);
  assert.deepEqual(requests, [url(0), url(1), url(2)]);
  broken = false;
  assert.deepEqual(await load([...ids, row(4).id]), [row(1), row(2)]);
  assert(!requests.some((path) => path.includes("?") || path === url(3)));
});

test("reading rejects off-site, cross-locale and ambiguous indexes before fetching a shard", async () => {
  for (const invalid of [
    [{ ...index[0], url: "https://other.invalid" + url(1) }],
    [{ ...index[0], url: url(1).replace("en-", "zh-TW-") }],
    [{ ...index[0], url: url(0) }],
    [{ ...index[0], ids: ["../"] }],
    [index[0], { ...index[1], ids: index[0].ids }],
    [index[0], { ...index[1], url: url(1) }],
  ]) {
    const calls = [];
    await assert.rejects(
      readSavedSignals(url(0), "en", [row(1).id], undefined, (path) => {
        calls.push(path);
        return Response.json(invalid);
      }),
      /Invalid reading/,
    );
    assert.deepEqual(calls, [url(0)]);
  }
});

test("reading never renders mismatched or malformed saved records", async () => {
  for (const patch of [
    { locale: "zh-TW" },
    { id: row(2).id },
    { daily: "../" },
    { summary: {} },
  ]) {
    const result = await readSavedSignals(
      url(0),
      "en",
      [row(1).id],
      undefined,
      (path) =>
        Response.json(path === url(0) ? index : [{ ...row(1), ...patch }]),
    );
    assert.deepEqual(result, []);
  }
});
