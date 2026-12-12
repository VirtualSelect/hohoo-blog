import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { designThemes } from "../lib/design-themes.mjs";

test("each theme and fallback angle has a distinct transparent Startrail frame", () => {
  const frames = [];
  for (const { id } of designThemes) {
    const prefix = id === "garden" ? "" : id + "-";
    for (const pose of ["left", "front", "right"]) {
      const frame = readFileSync(
        new URL(
          `../../../static/media/hohoo/startrail-${prefix}${pose}.webp`,
          import.meta.url,
        ),
      );
      // The VP8X header carries the alpha flag and 24-bit dimensions minus one.
      assert.equal(frame.toString("ascii", 8, 16), "WEBPVP8X", pose);
      assert.ok(frame[20] & 0x10, pose);
      const width = frame.readUIntLE(24, 3) + 1;
      const height = frame.readUIntLE(27, 3) + 1;
      assert.equal(width * 27, height * 32, pose);
      assert.ok(
        frames.every((previous) => !frame.equals(previous)),
        pose,
      );
      frames.push(frame);
    }
  }
});

test("Startrail source still exposes the three H sections and the star separately", () => {
  const mark = readFileSync(
    new URL("../../../static/brand/hohoo-startrail-mark.svg", import.meta.url),
    "utf8",
  );
  const outlines = [...mark.matchAll(/<path\b[^>]*\bd="([^"]+)"/g)];
  assert.equal(outlines.length, 4);
  for (const [, d] of outlines) {
    assert.equal(d.match(/[mM]/g)?.length, 1);
    assert.match(d, /[zZ]$/);
  }
});
