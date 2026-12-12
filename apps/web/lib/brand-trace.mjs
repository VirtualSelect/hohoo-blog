import { gunzipSync } from "node:zlib";

const stepMs = 2;
const limit = 0.04;
const windowMs = 2000;

// Same two seed-2017 CSVs and confirmation rule as plot_guarded.py.
function readTrace(buffer) {
  const [header, ...rows] = gunzipSync(buffer)
    .toString("utf8")
    .trimEnd()
    .split(/\r?\n/);
  if (!header.startsWith("t,x,y,vx,vy,") || rows.length !== 4000 / stepMs)
    throw Error("Unexpected seed 2017 trace format");
  let lowSince = null;
  let confirmedAt = null;
  const speed = [];
  for (const [index, row] of rows.entries()) {
    const [time, , , vx, vy] = row.split(",", 5);
    const ms = (index + 1) * stepMs;
    const value = Math.hypot(Number(vx), Number(vy));
    if (
      Math.abs(Number(time) * 1000 - ms) > 1e-6 ||
      !Number.isFinite(Number(time)) ||
      !vx ||
      !vy ||
      !Number.isFinite(value)
    )
      throw Error(`Invalid seed 2017 sample at ${ms} ms`);
    // Permanent loss is detected at 500 ms. Confirmation requires 300 ms
    // between the first and last consecutive in-limit physical samples.
    if (ms <= 500) continue;
    if (value > limit) lowSince = null;
    else lowSince ??= ms;
    if (lowSince !== null && ms - lowSince >= 300) confirmedAt ??= ms;
    if (confirmedAt !== null && ms - confirmedAt <= windowMs)
      speed.push(Number(value.toFixed(9)));
  }
  if (confirmedAt !== 1056 || speed.length !== windowMs / stepMs + 1)
    throw Error("Unexpected seed 2017 confirmation window");
  return speed;
}

export function brandTraceEvidence(read) {
  const original = readTrace(
    read(
      "reports/mujoco-staged-counterexamples-20261130/permanent__noise-008__impulse-hold__2017.csv.gz",
    ),
  );
  const guarded = readTrace(
    read(
      "reports/mujoco-guarded-2017-traces-20261130/permanent__noise-008__relative-margin__2017.csv.gz",
    ),
  );
  const firstCrossingMs = original.findIndex((v) => v > limit) * stepMs;
  if (firstCrossingMs !== 282 || guarded.some((v) => v > limit))
    throw Error("Seed 2017 no longer matches the published comparison");
  return { stepMs, limit, windowMs, firstCrossingMs, original, guarded };
}
