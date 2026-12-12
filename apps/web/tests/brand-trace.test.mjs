import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { gunzipSync, gzipSync } from "node:zlib";
import { brandTraceEvidence } from "../lib/brand-trace.mjs";

const root = new URL("../../../", import.meta.url);
const read = (path) => fs.readFileSync(new URL(path, root));

test("profile compares the same 1001 physical samples for each seed 2017 policy", () => {
  const trace = brandTraceEvidence(read);
  const { original, guarded, limit, stepMs, windowMs, firstCrossingMs } = trace;
  assert.deepEqual(
    [limit, stepMs, windowMs, firstCrossingMs],
    [0.04, 2, 2000, 282],
  );
  assert.equal(original.length, 1001);
  assert.equal(guarded.length, 1001);
  assert.equal(
    original.findIndex((v) => v > limit),
    141,
  );
  assert.equal(
    guarded.findIndex((v) => v > limit),
    -1,
  );
  assert.equal(original[141].toFixed(5), "0.04004");
  assert.equal(guarded[141].toFixed(5), "0.02649");
  assert.equal(Math.max(...original).toFixed(5), "0.04116");
  assert.equal(Math.max(...guarded).toFixed(5), "0.02950");
  assert.deepEqual(
    JSON.parse(read("apps/web/generated/brand-trace.json")),
    trace,
  );
});

test("a misaligned clock or missing speed must stop trace generation", () => {
  for (const replace of [
    (row) => row.replace(/^1\.056,/, "1.058,"),
    (row) => row.replace(/^((?:[^,]*,){3})[^,]+,/, "$1,"),
  ]) {
    assert.throws(
      () =>
        brandTraceEvidence((path) => {
          const csv = gunzipSync(read(path)).toString("utf8");
          return gzipSync(csv.replace(/^1\.056,.*$/m, replace));
        }),
      /Invalid seed 2017 sample at 1056 ms/,
    );
  }
});
