import type { ContentEntry, GlobalData, Locale, Messages } from "./site-types";
import type { ClientDocument, RadarSignal } from "./site-types";
import { writingEntries } from "../../../src/utils/localization.cjs";
import tracks from "../../../data/learning-paths.json" with { type: "json" };
import { isoWeek } from "../../../src/utils/radar.cjs";
import { firstPageSize } from "./radar-archive.mjs";
import { selectedHomeArticle } from "./home-selection.mjs";
import { postcardId, profileWorks } from "./profile.ts";

// Translator notes belong in source files, not in every HTML/Flight payload.
export function clientMessages(messages: Messages, route?: string): Messages {
  // The old theme dictionary has no current UI consumers. Journey copy belongs
  // to its own routes; the shared search dialog needs only its roadmap label.
  const journey = route === "journey" || route?.startsWith("journey/");
  return Object.fromEntries(
    Object.entries(messages)
      .filter(
        ([key]) =>
          route === undefined ||
          (!key.startsWith("theme.") &&
            (!key.startsWith("journey.") ||
              journey ||
              key === "journey.roadmapLabel")),
      )
      .map(([key, value]) => [key, value ? { message: value.message } : value]),
  );
}

// Detail bodies are needed only on their own route. Keep all discovery,
// relationship and filtering metadata in the shared index.
const detailFields = new Set([
  "localization",
  // Summaries already have locale-resolved title/description. These are read
  // only by the complete detail view, which is retained below.
  "titleTw",
  "descriptionTw",
  "itemIds",
  "resources",
  "sections",
  "design",
  "experimentLog",
  "architecture",
  "goalZh",
  "goalEn",
  "goalTw",
  "method",
  "methodEn",
  "methodTw",
  "result",
  "resultEn",
  "resultTw",
  "observations",
  "observationsEn",
  "observationsTw",
  "conclusion",
  "conclusionEn",
  "conclusionTw",
  "limitations",
  "limitationsEn",
  "limitationsTw",
  "reproduce",
  "reproduceEn",
  "reproduceTw",
  "zh",
  "en",
]);

export function clientGlobalData(
  data: GlobalData,
  locale: Locale,
  route: string,
): GlobalData {
  const href = (locale === "zh-CN" ? "" : "/" + locale) + "/" + route;
  const index = data["content-index"];
  const entries = index.entries.map(
    (entry): ContentEntry =>
      entry.href === href
        ? entry
        : (Object.fromEntries(
            Object.entries(entry).filter(([key]) => !detailFields.has(key)),
          ) as unknown as ContentEntry),
  );
  const byId = new Map(entries.map((entry) => [entry.id, entry]));
  return {
    ...data,
    "radar-pages": { preview: [] },
    "content-index": {
      entries,
      // Preserve order and reuse references so React Flight serializes each
      // entry once instead of duplicating the entire activity index per page.
      activity: index.activity.map((entry) => byId.get(entry.id) || entry),
    },
  };
}

// Search loads its full index on demand. Its empty state uses the latest three
// writing entries alongside the discovery links needed by the current page.
export function pageGlobalData(
  data: GlobalData,
  locale: Locale,
  route: string,
  document: ClientDocument | null,
  signals: RadarSignal[] = [],
): GlobalData {
  const compact = clientGlobalData(data, locale, route);
  const entries = compact["content-index"].entries;
  const href = (locale === "zh-CN" ? "" : "/" + locale) + "/" + route;
  const detail =
    !document &&
    entries.find(
      (entry) =>
        entry.href === href &&
        ["lab", "project", "note", "paper", "radar-digest"].includes(
          entry.type,
        ),
    );
  const radar = route === "radar" || route.startsWith("radar/weekly");
  const about = route === "about";
  if (
    (!document &&
      !detail &&
      !radar &&
      !about &&
      route !== "" &&
      route !== "explore") ||
    document?.frontMatter.landing
  )
    return compact;
  const selected = new Set<string>(
    writingEntries(entries)
      .slice(0, 3)
      .map((e: ContentEntry) => e.id),
  );
  const article = document && ["docs", "blog"].includes(document.kind);
  const readingTrack = article
    ? tracks.find((track) =>
        track.steps.some(
          (step) => step.id === document?.frontMatter.learning_step,
        ),
      )
    : undefined;
  const readingSteps = new Set(readingTrack?.steps.map((step) => step.id));
  if (route === "explore") {
    // Home needs the latest writing plus every switchable direction, not
    // the full directory, activity feed or unrelated learning paths.
    for (const { domain } of tracks) {
      const article = selectedHomeArticle(entries, domain);
      if (article) selected.add(article.id);
    }
    for (const type of ["project", "lab"]) {
      const example = entries.find((entry) => entry.type === type);
      if (example) selected.add(example.id);
    }
  }
  if (route === "") {
    selected.add(postcardId);
    for (const work of profileWorks) {
      selected.add(work.projectId);
      selected.add(work.articleId);
    }
  }
  if (radar) {
    for (const signal of signals)
      for (const id of signal.related || []) selected.add(id);
  }
  if (detail) {
    selected.add(detail.id);
    for (const id of [
      ...(detail.related || []),
      ...(detail.prerequisites || []),
    ])
      selected.add(id);
  }
  if (article && document) {
    const id =
      (document.kind === "blog" ? "blog:" : "doc:") + document.metadata.id;
    selected.add(id);
    for (const linked of [
      ...(document.frontMatter.related || []),
      ...(document.frontMatter.prerequisites || []),
    ])
      selected.add(linked);
    const step = tracks
      .flatMap<(typeof tracks)[number]["steps"][number]>((track) => track.steps)
      .find((step) => step.id === document.frontMatter.learning_step);
    for (const id of step?.followUps || []) selected.add(id);
  }
  return {
    ...(route === "" && {
      resumeLinks: Object.fromEntries(
        compact["learning-index"].entries.map(({ stepId, permalink }) => [
          stepId,
          permalink,
        ]),
      ),
    }),
    "content-index": {
      entries: entries.filter(
        (entry) =>
          selected.has(entry.id) ||
          (about && entry.type === "project" && entry.status !== "archived"),
      ),
      activity: [],
    },
    // Reading context needs the complete current route (numbering, neighbors,
    // progress), but not every other route. The learning landing keeps all data.
    "learning-index": {
      entries: compact["learning-index"].entries.filter((entry) =>
        readingSteps.has(entry.stepId),
      ),
    },
    "radar-pages": { preview: [] },
  };
}

export function pageSignals(
  items: RadarSignal[],
  route: string,
): RadarSignal[] {
  if (route.startsWith("radar/weekly/"))
    return items.filter(
      (item) => isoWeek(item.publishedAt) === route.split("/").pop(),
    );
  if (route.startsWith("news/daily/"))
    return items.filter((item) =>
      item.collectedAt.startsWith(route.split("/").pop()!),
    );
  if (route === "reading")
    return items.map(
      ({
        id,
        title,
        summary,
        url,
        sourceId,
        sourceName,
        publishedAt,
        collectedAt,
        category,
        locale,
        translationStatus,
      }) => ({
        id,
        title,
        summary,
        url,
        sourceId,
        sourceName,
        publishedAt,
        collectedAt,
        category,
        locale,
        translationStatus,
      }),
    );
  if (/^docs\/(ai-apps|llm|embodied-ai)$/.test(route))
    return items
      .filter((item) => item.category === route.split("/")[1])
      .sort((a, b) => b.publishedAt.localeCompare(a.publishedAt))
      .slice(0, 3);
  return route === "radar" ? items.slice(0, firstPageSize) : [];
}
