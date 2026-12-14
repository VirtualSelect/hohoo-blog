import fs from "node:fs";
const base = process.env.PREVIEW_URL || "http://localhost:4181";
const errors = [];
let count = 0;
for (const locale of ["zh-CN", "zh-TW", "en"]) {
  const data = JSON.parse(
    fs.readFileSync(
      new URL("../generated/" + locale + ".json", import.meta.url),
      "utf8",
    ),
  );
  const prefix = locale === "zh-CN" ? "" : "/" + locale;
  for (const route of data.routes) {
    const url = base + (route ? prefix + "/" + route : prefix || "/");
    const response = await fetch(url),
      html = await response.text();
    count++;
    if (
      response.status !== 200 ||
      !html.includes("<h1") ||
      html.includes("Application error:") ||
      html.includes('"digest":')
    )
      errors.push({ url, status: response.status });
    if (!html.includes('lang="' + locale + '"'))
      errors.push({ url, error: "html language" });
    if (route === "radar") {
      // Inspect the static markup before hydration, including tied timestamps.
      const main = html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)?.[1] || "";
      const headlines = [...main.matchAll(/data-headline="([^"]+)"/g)].map(
        (match) => match[1],
      );
      const expected = data.items.slice(0, 6).map((item) => item.id);
      if (
        main.match(/data-lead="([^"]+)"/)?.[1] !== expected[0] ||
        headlines.join() !== (expected.length > 1 ? expected.join() : "") ||
        !main.includes(`href="${prefix}/radar/rss.xml"`) ||
        !main.includes('id="radar-query"')
      )
        errors.push({
          url,
          error: "Radar cover, headline order or archive access",
        });
    }
    if (route === "" || route === "explore") {
      const profile = route === "";
      const main = html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)?.[1] || "";
      if (
        main.includes('id="selected-work"') !== profile ||
        main.includes('id="postcard-heading"') !== profile ||
        main.includes('id="theme-object"') === profile ||
        main.includes('id="atlas-title"') === profile ||
        !main.includes(
          `href="${profile ? prefix + "/explore" : prefix || "/"}"`,
        )
      )
        errors.push({
          url,
          error: "Profile and blog must be distinct, linked static pages",
        });
    }
  }
  for (const [from, to] of [
    [prefix + "/aboutMe", prefix + "/about"],
    [prefix + "/news", prefix + "/radar"],
    [prefix + "/lab", prefix + "/labs"],
    [prefix + "/blog/a%20new%20milestone", prefix + "/blog/a-new-milestone"],
    [prefix + "/hohoo", prefix || "/"],
    [(prefix || "/") + "?track=llm", prefix + "/explore?track=llm"],
    [(prefix || "/") + "?question=robot", prefix + "/explore?question=robot"],
  ]) {
    const r = await fetch(base + from, { redirect: "manual" });
    if (r.status !== 308 || r.headers.get("location") !== to)
      errors.push({
        from,
        status: r.status,
        location: r.headers.get("location"),
      });
  }
  for (const route of ["blog/rss.xml", "news/rss.xml", "radar/rss.xml"]) {
    const r = await fetch(base + prefix + "/" + route);
    if (r.status !== 200 || !(await r.text()).startsWith("<?xml"))
      errors.push({ route, locale, error: "RSS" });
  }
}
for (const prefix of ["", "/en", "/zh-TW"]) {
  const missing = await fetch(base + prefix + "/a-route-that-does-not-exist");
  const html = await missing.text();
  if (missing.status !== 404)
    errors.push({ prefix, status: missing.status, error: "Missing 404" });
  if (
    !html.includes("<title>404 · Hohoo</title>") ||
    !html.includes('name="robots" content="noindex"') ||
    !html.includes('role="search"') ||
    !html.includes('name="q"')
  )
    errors.push({ prefix, error: "Incomplete 404 recovery page" });
}
console.log(JSON.stringify({ pages: count, errors }, null, 2));
if (errors.length) process.exitCode = 1;
