import fs from "node:fs";
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import { validateJourney, validateVirtualLabs } from "../lib/journey.mjs";
import matter from "gray-matter";
import { marked } from "marked";
import sanitize from "sanitize-html";
import { articleImage, articleVideo } from "../lib/article-media.mjs";
import { canonicalPath } from "../lib/visitor-stats.mjs";
import { questionEvidence } from "../lib/question-evidence.mjs";
import { radarContentAsset } from "../lib/radar-content.mjs";
import {
  archiveIndex,
  archiveParts,
  chunkSize,
} from "../lib/radar-archive.mjs";
import { radarSnapshot } from "../lib/radar-snapshot.mjs";
import { buildSearchSections } from "../lib/search-sections-build.mjs";
import { writeSearchIndexes } from "../lib/search-index-build.mjs";
import { stripMdxImports } from "../lib/markdown-source.mjs";
import { embodiedGuideEvidence } from "../lib/embodied-guide.mjs";
import { sessionStrategyEvidence } from "../lib/session-evidence.mjs";
import { brandTraceEvidence } from "../lib/brand-trace.mjs";
import { clientMessages, statusLabels } from "../lib/client-content.ts";
import { locales } from "../lib/site-types.ts";
import { profileMetadata } from "../lib/profile.ts";
const require = createRequire(import.meta.url);
const topics = require("../../../data/topics.js").default;
const here = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const root = path.resolve(here, "../..");
const {
  collectContent,
  activity,
} = require("../../../lib/content/content-index.cjs");
const { collectEntries } = require("../../../lib/content/learning-index.cjs");
const { learningMetadata } = require("../../../lib/content/learning-paths.cjs");
const { signals, isoWeek } = require("../../../src/utils/radar.cjs");
const { projectSignal } = require("../../../src/utils/radar-locale.cjs");
const { publicationFacts } = require("../../../src/utils/radar-provenance.cjs");
const { resolveManifest } = require("../../../scripts/i18n/check.cjs");
const Prism = require("prismjs");
require("prismjs/components/prism-java");
require("prismjs/components/prism-json");
require("prismjs/components/prism-bash");
require("prismjs/components/prism-typescript");
const json = (p) => JSON.parse(fs.readFileSync(path.join(root, p), "utf8"));
const walk = (p) =>
  fs
    .readdirSync(p, { withFileTypes: true })
    .flatMap((e) =>
      e.isDirectory() ? walk(path.join(p, e.name)) : [path.join(p, e.name)],
    );
const output = path.join(here, "generated");
fs.mkdirSync(output, { recursive: true });
const put = (p, v) => fs.writeFileSync(path.join(output, p), JSON.stringify(v));
put(
  "question-evidence.json",
  questionEvidence((file) => fs.readFileSync(path.join(root, file), "utf8")),
);
put("manifest.json", resolveManifest());
// One cacheable UI dictionary instead of repeating labels in every HTML
// document and Flight response. Source notes and long server copy stay out.
const labels = Object.fromEntries(
  locales.map((locale) => [
    locale,
    clientMessages(json(`i18n/${locale}/code.json`)),
  ]),
);
put("client-messages.json", labels);
put(
  "status-labels.json",
  Object.fromEntries(
    locales.map((locale) => [locale, statusLabels(locale, labels[locale])]),
  ),
);
put(
  "brand-trace.json",
  brandTraceEvidence((file) => fs.readFileSync(path.join(root, file))),
);
put(
  "session-evidence.json",
  sessionStrategyEvidence((file) =>
    fs.readFileSync(path.join(root, file), "utf8"),
  ),
);
put(
  "embodied-guide.json",
  embodiedGuideEvidence((file) =>
    fs.readFileSync(path.join(root, file), "utf8"),
  ),
);
const journey = validateJourney(json("data/journey.json"));
const virtualLabs = validateVirtualLabs(
  json("data/journey-labs.json"),
  journey,
);
const basePages = [
  "journey",
  "journey/virtual-lab",
  "",
  "articles",
  "learning",
  "build",
  "projects",
  "labs",
  "notes",
  "papers",
  "reading",
  "research",
  "timeline",
  "now",
  "about",
  "explore",
  "subscribe",
  "changelog",
  "radar",
  "radar/weekly",
  "blog",
  "blog/tags",
  "blog/tags/blog",
  "blog/archive",
];
const contentAssets = [];
fs.mkdirSync(path.join(here, "public", "radar-content"), { recursive: true });
const newsRecords = json("data/news/items.json");
const newsConfig = json("config/news-sources.json");
const snapshot = radarSnapshot(newsRecords, newsConfig);
fs.mkdirSync(path.join(here, "public", "radar"), { recursive: true });
fs.writeFileSync(
  path.join(here, "public", "radar", "snapshot.json"),
  JSON.stringify(snapshot),
);
const rawNews = newsRecords.map((item) => {
  const asset = radarContentAsset(item);
  if (!asset) return item;
  fs.writeFileSync(path.join(here, "public", asset.url.slice(1)), asset.json);
  contentAssets.push(asset.url);
  return { ...item, feedContentUrl: asset.url };
});
const rawSignals = signals(rawNews, newsConfig);
for (const locale of ["zh-CN", "zh-TW", "en"]) {
  const prefix = locale === "zh-CN" ? "" : "/" + locale;
  const documents = [];
  const docs = [];
  const blogPosts = [];
  for (const kind of ["docs", "blog", "news/daily"]) {
    const contentRoot = path.join(
      root,
      kind === "news/daily" ? "src/pages/news/daily" : kind,
    );
    for (const file of walk(contentRoot).filter((p) => /\.(md|mdx)$/.test(p))) {
      const relative = path.relative(contentRoot, file).replaceAll("\\", "/");
      if (
        kind === "docs" &&
        ((!relative.includes("/") && relative !== "intro.md") ||
          relative.startsWith("templates/"))
      )
        continue;
      let translated = path.join(root, "i18n", locale, kind, relative);
      const source = matter(fs.readFileSync(file, "utf8"));
      const local =
        locale !== "zh-CN" && fs.existsSync(translated)
          ? matter(fs.readFileSync(translated, "utf8"))
          : source;
      let f = { ...source.data, ...local.data };
      if (f.draft || f.unlisted) continue;
      const id =
        f.id ||
        (kind === "blog" ? f.slug : undefined) ||
        relative.replace(/\.(md|mdx)$/, "");
      const slug = String(f.slug || id).replace(/^\//, "");
      // Component-based topic pages already translate their body from this registry.
      // Use that same copy for metadata when no localized Markdown shell exists.
      const topic =
        kind === "docs" && f.landing && local === source && locale !== "zh-CN"
          ? topics.find((topic) => topic.id === slug)
          : null;
      if (topic)
        f = {
          ...f,
          title: locale === "en" ? topic.en : topic.titleTw,
          description: locale === "en" ? topic.english : topic.descriptionTw,
        };
      if (kind === "docs") f = learningMetadata(id, f);
      const route = kind + "/" + slug;
      const description =
        f.description ||
        local.content
          .split("<!-- truncate -->")[0]
          .trim()
          .replace(/[#*`]/g, "")
          .slice(0, 170);
      const meta = {
        id,
        title: f.title,
        description,
        frontMatter: f,
        permalink: prefix + "/" + route,
      };
      if (kind === "docs") docs.push(meta);
      else if (kind === "blog")
        blogPosts.push({
          metadata: {
            ...meta,
            date: f.date,
            readingTime: Math.max(
              1,
              Math.round(
                local.content
                  .replace(/```[\s\S]*?```/g, " ")
                  .replace(/[#*`>\-|]/g, " ")
                  .replace(/\s+/g, " ")
                  .trim().length / 400,
              ),
            ),
          },
        });
      const headings = [];
      const counts = new Map();
      const renderer = new marked.Renderer();
      renderer.code = function ({ text, lang }) {
        const language = (lang || "text").split(/\s/)[0];
        const grammar = Prism.languages[language];
        const escaped = text
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;");
        return (
          '<pre><code class="language-' +
          language.replace(/[^a-z0-9-]/gi, "") +
          '">' +
          (grammar ? Prism.highlight(text, grammar, language) : escaped) +
          "</code></pre>"
        );
      };
      renderer.heading = function ({ tokens, depth }) {
        const text = this.parser.parseInline(tokens);
        const base = text
          .replace(/<[^>]*>/g, "")
          .toLowerCase()
          .replace(/[^\p{L}\p{N}]+/gu, "-")
          .replace(/^-|-$/g, "");
        const count = counts.get(base) || 0;
        counts.set(base, count + 1);
        const id = base + (count ? "-" + count : "");
        if (depth === 2 || depth === 3)
          headings.push({ id, text: text.replace(/<[^>]*>/g, ""), depth });
        return `<h${depth} id="${id}">${text}</h${depth}>`;
      };
      let body = stripMdxImports(local.content).replace(
        /^:::\w+[^\S\r\n]*(.*)\r?\n([\s\S]*?)^:::[^\S\r\n]*$/gm,
        (_, title, content) =>
          "> **" +
          title +
          "**\n>\n" +
          content
            .trim()
            .split(/\r?\n/)
            .map((line) => "> " + line)
            .join("\n"),
      );
      body = body.replace(
        /\]\(\.\/([^)]*)\.md\)/g,
        (_, p) => `](${prefix}/docs/${p.replace(/\/index$/, "")})`,
      );
      let html = marked.parse(body, { renderer });
      html = sanitize(html, {
        allowedTags: [
          ...sanitize.defaults.allowedTags,
          "img",
          "details",
          "summary",
          "video",
        ],
        allowedAttributes: {
          ...sanitize.defaults.allowedAttributes,
          "*": ["id", "class"],
          img: ["src", "alt", "width", "height", "loading"],
          video: [
            "src",
            "poster",
            "controls",
            "preload",
            "playsinline",
            "width",
            "height",
            "aria-label",
          ],
        },
        transformTags: {
          img: articleImage,
          video: articleVideo,
          a: (tag, attrs) => {
            if (
              locale !== "zh-CN" &&
              attrs.href?.startsWith("/") &&
              !/^\/(en|zh-TW)(\/|$)/.test(attrs.href)
            )
              attrs.href = prefix + attrs.href;
            return { tagName: tag, attribs: attrs };
          },
        },
      });
      documents.push({
        route,
        kind,
        metadata: meta,
        frontMatter: f,
        html,
        headings,
        sourceFallback: local === source && locale !== "zh-CN",
      });
    }
  }
  const allContent = { docs, blogPosts };
  const entries = collectContent(allContent, prefix);
  const items = rawSignals.map((i) => projectSignal(i, locale));
  // Daily archives retain individual collected records, before event clustering.
  const dailyItems = rawNews.map((i) => projectSignal(i, locale));
  const weeks = [...new Set(items.map((i) => isoWeek(i.publishedAt)))];
  const search = entries
    .filter((e) => e.translationStatus !== "MISSING")
    .map((e) => ({
      id: e.id,
      title: e.title,
      description: e.description,
      href: e.href,
      type: e.type,
      articleKind: e.articleKind,
      topic: e.domain,
      tags: e.tags || [],
      status: e.status,
    }));
  const { workshopSearchEntries } = await import("../lib/workshop-catalog.mjs");
  search.push({
    ...profileMetadata[locale],
    id: "profile:hohoo",
    type: "profile",
    href: prefix || "/",
    tags: ["Hohoo", "VirtualSelect", "GitHub", "作者", "author"],
  });
  search.push(...workshopSearchEntries(locale));
  const journeyMessages = json(`i18n/${locale}/code.json`);
  search.push({
    id: "virtual-lab",
    title: journeyMessages["journey.virtual.title"].message,
    description: journeyMessages["journey.virtual.intro"].message,
    type: "learning",
    href: prefix + "/journey/virtual-lab",
    status: "planning",
    tags: virtualLabs.engines.map((e) => e.name),
  });
  search.push({
    id: "journey",
    title: journeyMessages["journey.title"].message,
    description: journeyMessages["journey.intro"].message,
    type: "learning",
    href: prefix + "/journey",
    tags: ["ROS2", "VLA", "Agent", "MuJoCo"],
    status: "planning",
  });
  const routes = [
    ...new Set([
      ...basePages,
      ...documents.map((d) => d.route),
      ...entries
        .filter((e) => ["project", "lab", "note"].includes(e.type))
        .map((e) => e.href.slice(prefix.length + 1)),
      ...weeks.map((w) => "radar/weekly/" + w),
    ]),
  ];
  const globalData = {
    "content-index": {
      entries,
      activity: activity(
        entries.filter((e) => e.translationStatus !== "MISSING"),
      ),
    },
    "learning-index": { entries: collectEntries(allContent) },
    "radar-pages": { preview: items.slice(0, 3) },
  };
  if (locale === "zh-CN") {
    put(
      "visitor-paths.json",
      [
        ...new Set([
          ...entries.map((entry) => canonicalPath(entry.href)),
          ...routes.map((route) => canonicalPath("/" + route)),
        ]),
      ]
        .filter(Boolean)
        .sort(),
    );
  }
  const searchIndexes = writeSearchIndexes(
    here,
    locale,
    search,
    buildSearchSections(documents, entries),
    items,
  );
  fs.mkdirSync(path.join(here, "public", "radar-data"), { recursive: true });
  function writeRadarAsset(records) {
    const json = JSON.stringify(records);
    const name = `${locale}-${createHash("sha256").update(json).digest("hex").slice(0, 16)}.json`;
    fs.writeFileSync(path.join(here, "public", "radar-data", name), json);
    return "/radar-data/" + name;
  }
  const parts = archiveParts(items);
  const radarChunks = parts.map(writeRadarAsset);
  const readingIndex = parts.map((rows, i) => ({
    url: radarChunks[i],
    ids: rows.map((row) => row.id),
  }));
  // Reuse historical shards. Only the first screen and pre-clustering records
  // absent from the main feed need additional reading-list data.
  const indexed = new Set(readingIndex.flatMap((part) => part.ids));
  const primary = new Set(items.map((item) => item.id));
  const extra = dailyItems
    .filter((row) => !indexed.has(row.id))
    .map(
      ({
        id,
        title,
        summary,
        category,
        locale,
        translationStatus,
        collectedAt,
      }) => ({
        id,
        title,
        summary,
        category,
        locale,
        translationStatus,
        ...(!primary.has(id) && { daily: collectedAt.slice(0, 10) }),
      }),
    );
  const readingChunks = [];
  for (let start = 0; start < extra.length; start += chunkSize) {
    const rows = extra.slice(start, start + chunkSize);
    const url = writeRadarAsset(rows);
    readingChunks.push(url);
    readingIndex.push({ url, ids: rows.map((row) => row.id) });
  }
  put(locale + ".json", {
    locale,
    routes,
    documents,
    dailyItems,
    globalData,
    items,
    radarArchive: {
      snapshot,
      chunks: radarChunks,
      sizes: parts.map((rows) => rows.length),
      indexUrl: writeRadarAsset(archiveIndex(items, parts)),
      readingIndexUrl: writeRadarAsset(readingIndex),
      readingChunks,
      contentAssets,
      weeks,
      total: items.length,
      sources: [...new Map(items.map((i) => [i.sourceId, i.sourceName]))],
      lastCollected: snapshot.latestCollectedAt || undefined,
    },
    search,
    ...searchIndexes,
    weeks,
  });
  const escape = (s) =>
    String(s || "").replace(
      /[<>&"']/g,
      (c) =>
        ({
          "<": "&lt;",
          ">": "&gt;",
          "&": "&amp;",
          '"': "&quot;",
          "'": "&apos;",
        })[c],
    );
  const feed = (title, list) =>
    '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>' +
    escape(title) +
    "</title><link>https://huhohoo.com" +
    prefix +
    "</link><description>" +
    escape(title) +
    "</description><language>" +
    locale +
    "</language>" +
    list
      .map(
        (e) =>
          "<item><title>" +
          escape(e.title) +
          "</title><link>" +
          escape(e.url) +
          '</link><guid isPermaLink="false">' +
          escape(e.id) +
          "</guid><description>" +
          escape(e.description) +
          "</description>" +
          (e.date
            ? "<pubDate>" + new Date(e.date).toUTCString() + "</pubDate>"
            : "") +
          "</item>",
      )
      .join("") +
    "</channel></rss>";
  for (const [target, title, list] of [
    [
      "blog/rss.xml",
      "Hohoo / Writing",
      entries
        .filter(
          (e) =>
            ["doc", "blog"].includes(e.type) &&
            e.status === "published" &&
            e.translationStatus !== "MISSING",
        )
        .sort(
          (a, b) =>
            (b.date || "").localeCompare(a.date || "") ||
            a.id.localeCompare(b.id),
        )
        .map((e) => ({ ...e, url: "https://huhohoo.com" + e.href })),
    ],
    [
      "news/rss.xml",
      "Hohoo / AI Radar",
      items.map((e) => ({
        ...e,
        date: e.publishedAt,
        description: [
          e.summary,
          ...publicationFacts(e, locale).map(
            (f) =>
              f.label + ": " + f.value + (f.href ? " (" + f.href + ")" : ""),
          ),
        ]
          .filter(Boolean)
          .join(" · "),
      })),
    ],
    [
      "radar/rss.xml",
      "Hohoo / AI Radar",
      items.map((e) => ({
        ...e,
        date: e.publishedAt,
        description: [
          e.summary,
          ...publicationFacts(e, locale).map(
            (f) =>
              f.label + ": " + f.value + (f.href ? " (" + f.href + ")" : ""),
          ),
        ]
          .filter(Boolean)
          .join(" · "),
      })),
    ],
  ]) {
    const dest = path.join(here, "public", prefix, target);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, feed(title, list));
  }
}
// Static assets stay authored in one place; regenerate for every build.
fs.mkdirSync(path.join(here, "public"), { recursive: true });
fs.cpSync(path.join(root, "static"), path.join(here, "public"), {
  recursive: true,
});
const brakingEvidence = {
  "mujoco-dropout-braking": {
    "dropout-results.json": "mujoco-dropout-braking-20261129.json",
    "robustness-results.json": "mujoco-braking-robustness-20261129.json",
  },
  "mujoco-sustained-stopping": {
    "sustained-results.json": "mujoco-sustained-stopping-20261129.json",
    "staged-results.json": "mujoco-staged-braking-20261130.json",
    "guarded-results.json": "mujoco-guarded-braking-20261130.json",
  },
};
for (const [study, evidence] of Object.entries(brakingEvidence)) {
  const dir = path.join(here, "public", "research", study);
  fs.mkdirSync(dir, { recursive: true });
  for (const [publicName, file] of Object.entries(evidence)) {
    fs.copyFileSync(
      path.join(root, "reports", file),
      path.join(dir, publicName),
    );
  }
}
console.log(
  "Next content: three locales, existing metadata validation and static assets generated.",
);
