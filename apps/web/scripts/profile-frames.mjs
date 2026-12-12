// Offline authoring only. Use an existing Playwright install and Chromium.
// PLAYWRIGHT_MODULE=/path/to/playwright CHROME_PATH=/path/to/chrome \
//   node apps/web/scripts/profile-frames.mjs [--output /path/to/preview]
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire, stripTypeScriptTypes } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { designThemes } from "../lib/design-themes.mjs";

const { values } = parseArgs({
  options: {
    playwright: {
      type: "string",
      default: process.env.PLAYWRIGHT_MODULE || "playwright",
    },
    chrome: { type: "string", default: process.env.CHROME_PATH },
    output: {
      type: "string",
      default: fileURLToPath(
        new URL("../../../static/media/hohoo/", import.meta.url),
      ),
    },
  },
});
const { chromium } = createRequire(import.meta.url)(values.playwright);
const source = (url) => readFile(new URL(url, import.meta.url), "utf8");
const three = import.meta.resolve("three");
const loader = "three/addons/loaders/SVGLoader.js";
const assets = {
  core: await source(new URL("./three.core.js", three)),
  renderer: await source(three),
  loader,
  loaderCode: await source(import.meta.resolve(loader)),
  scene: stripTypeScriptTypes(
    await source("../components/brand-sculpture-scene.ts"),
  ),
  mark: await source("../../../static/brand/hohoo-startrail-mark.svg"),
  // Garden keeps the approved original frames and their unprefixed filenames.
  designs: designThemes
    .map((theme) => theme.id)
    .filter((id) => id !== "garden"),
};

const browser = await chromium.launch({
  headless: true,
  executablePath: values.chrome,
  args: ["--enable-unsafe-swiftshader", "--disable-background-networking"],
});
try {
  const page = await browser.newPage({
    offline: true,
    viewport: { width: 1440, height: 1215 },
  });
  const errors = [];
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  const frames = await page.evaluate(async (assets) => {
    // Blob URLs avoid a server and ensure we capture the current local sources.
    const moduleUrl = (code) =>
      URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
    const map = document.createElement("script");
    map.type = "importmap";
    map.textContent = JSON.stringify({
      imports: {
        three: moduleUrl(
          assets.renderer.replaceAll("./three.core.js", moduleUrl(assets.core)),
        ),
        [assets.loader]: moduleUrl(assets.loaderCode),
      },
    });
    document.head.appendChild(map);
    const { createBrandScene } = await import(moduleUrl(assets.scene));
    const canvas = document.createElement("canvas");
    const model = createBrandScene(canvas, assets.mark, assets.designs[0]);
    const frames = {};
    try {
      if (canvas.width !== 1440 || canvas.height !== 1215)
        throw new Error("Unexpected Startrail canvas size");
      for (const design of assets.designs) {
        model.setDesign(design);
        for (const [pose, yaw] of [
          ["left", 0],
          ["front", 0.36],
          ["right", 0.93],
        ]) {
          model.reset();
          if (yaw) model.rotate(yaw, 0);
          // Capture synchronously, before the drawing buffer is cleared.
          const image = canvas.toDataURL("image/webp", 0.94);
          if (!image.startsWith("data:image/webp;base64,"))
            throw new Error("WebP encoder unavailable");
          frames[`startrail-${design}-${pose}.webp`] = image.split(",")[1];
        }
      }
      return frames;
    } finally {
      model.dispose();
    }
  }, assets);
  if (errors.length) throw new Error(errors.join("\n"));
  if (new Set(Object.values(frames)).size !== assets.designs.length * 3)
    throw new Error("Missing or duplicate Startrail views");
  await mkdir(values.output, { recursive: true });
  for (const [filename, encoded] of Object.entries(frames)) {
    const bytes = Buffer.from(encoded, "base64");
    await writeFile(path.join(values.output, filename), bytes);
    console.log(filename, bytes.length);
  }
} finally {
  await browser.close();
}
