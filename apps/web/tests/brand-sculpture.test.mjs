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

test("each profile has a local, script-free backdrop and separate previews for both homepages", () => {
  const read = (path) =>
    readFileSync(new URL("../../../static/media/" + path, import.meta.url));
  const plates = new Set();
  for (const { id } of designThemes) {
    const plate = read("hohoo/plate-" + id + ".svg").toString();
    assert.match(plate, /viewBox="0 0 640 540"/);
    assert.doesNotMatch(plate, /<script|href="(?!#)|url\((?!#)/i);
    plates.add(plate);
    const cover = read("theme-previews/profile-" + id + ".jpg");
    assert.equal(cover.readUInt16BE(0), 0xffd8);
    assert.ok(!cover.equals(read("theme-previews/" + id + ".jpg")));
  }
  assert.equal(plates.size, designThemes.length);
});
