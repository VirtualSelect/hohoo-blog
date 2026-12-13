import test from "node:test";
import assert from "node:assert/strict";
import {
  blogFragmentTarget,
  languageUrl,
  localizedPath,
} from "../lib/navigation.ts";

test("language changes discard stale anchors while preserving page and filters", () => {
  for (const [route, hash] of [
    ["journey", "architecture"],
    ["journey/virtual-lab", "gazebo-ros2"],
    ["docs/ai-apps/java-first-llm", "%E5%A4%9A%E8%BD%AE%E5%AF%B9%E8%AF%9D"],
    ["radar", "signal-example"],
    ["", "main-content"],
    ["explore", "theme-object"],
  ]) {
    const current = `https://huhohoo.com/en/${route}?q=ROS2&source=official#${hash}`;
    for (const locale of ["zh-CN", "zh-TW", "en"]) {
      const prefix = locale === "zh-CN" ? "" : "/" + locale;
      assert.equal(
        languageUrl(locale, route, current),
        (route ? `${prefix}/${route}` : prefix || "/") +
          "?q=ROS2&source=official",
      );
    }
  }
});

test("only the signal currently open in the reader survives a language switch", () => {
  const anchor = "signal-18342fcef23f1ef96192";
  const filters = "?section=milestones&source=aihot&q=%E6%A8%A1%E5%9E%8B";
  const current = "https://huhohoo.com/radar" + filters + "#" + anchor;
  for (const locale of ["zh-CN", "zh-TW", "en"]) {
    const radar = localizedPath(locale, "radar") + filters;
    assert.equal(
      languageUrl(locale, "radar", current, anchor),
      radar + "#" + anchor,
    );
    // Missing or stale IDs must not reopen an empty reader.
    for (const stale of [undefined, "", "signal-13aaeb7f84a286e13aa2"]) {
      assert.equal(languageUrl(locale, "radar", current, stale), radar);
    }
    for (const malformed of [anchor + "/next", "signal-example", "signal-1"]) {
      assert.equal(
        languageUrl(
          locale,
          "radar",
          current.replace(anchor, malformed),
          malformed,
        ),
        radar,
      );
    }
    assert.equal(
      languageUrl(locale, "radar/weekly", current, anchor),
      localizedPath(locale, "radar/weekly") + filters,
    );
  }
});

test("old blog fragments go to the matching locale without moving profile anchors", () => {
  for (const [locale, root] of [
    ["zh-CN", "/"],
    ["zh-TW", "/zh-TW"],
    ["en", "/en"],
  ]) {
    assert.equal(localizedPath(locale, ""), root);
    const blog = (root === "/" ? "" : root) + "/explore";
    assert.equal(localizedPath(locale, "explore"), blog);
    for (const hash of [
      "#theme-object",
      "#atlas-recent-heading",
      "#research-routes",
      "#track-rag",
      "#plans-llm",
      "#step-first-call",
    ]) {
      assert.equal(
        blogFragmentTarget(locale, hash, "?via=post"),
        blog + "?via=post" + hash,
      );
    }
    for (const hash of [
      "",
      "#selected-work",
      "#profile-trace",
      "#main-content",
      "#postcard-heading",
      "#other",
    ]) {
      assert.equal(blogFragmentTarget(locale, hash, "?via=post"), null);
    }
  }
});

test("language changes without a fragment preserve encoded queries and clean paths", () => {
  assert.equal(
    languageUrl(
      "en",
      "radar",
      "https://huhohoo.com/radar?q=%E6%9C%BA%E5%99%A8%E4%BA%BA",
    ),
    "/en/radar?q=%E6%9C%BA%E5%99%A8%E4%BA%BA",
  );
  assert.equal(languageUrl("zh-CN", "", "https://huhohoo.com/en"), "/");
});
