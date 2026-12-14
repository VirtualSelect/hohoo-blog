import type { ContentEntry, GlobalData, Locale, Messages } from "./site-types";
import type { ClientDocument, ContentType, RadarSignal } from "./site-types";
import { writingEntries } from "../../../src/utils/localization.cjs";
import tracks from "../../../data/learning-paths.json" with { type: "json" };
import { isoWeek } from "../../../src/utils/radar.cjs";
import { firstPageSize } from "./radar-archive.mjs";
import { selectedHomeArticle } from "./home-selection.mjs";
import { postcardId, profileWorks } from "./profile.ts";

// Journey copy is rendered on the server. Its search label also appears in
// the shared dialog. Keep translator notes out of the browser dictionary.
export function clientMessages(messages: Messages): Messages {
  return Object.fromEntries(
    Object.entries(messages)
      .filter(
        ([key]) =>
          key === "journey.roadmapLabel" ||
          !/^(theme|journey|home|filter|articles|nav|build|learning)\./.test(
            key,
          ),
      )
      .map(([key, value]) => [key, value ? { message: value.message } : value]),
  );
}

// Profile cards only need these short labels. Resolve them at build time so
// displaying a project status doesn't pull the full dictionary into the hero.
export function statusLabels(locale: Locale, messages: Messages) {
  const label = (key: string, zh: string, en: string) =>
    locale === "en" ? en : messages[key]?.message || zh;
  const planned = label("label.planned", "已规划", "PLANNED");
  return {
    planning: planned,
    planned,
    inconclusive: label("label.inconclusive", "尚无定论", "INCONCLUSIVE"),
    experiment: label("ui.22133c81a1", "实验中", "Experiment"),
    learning: label("status.learning", "学习中", "Learning"),
    archived: label("label.archived", "已归档", "ARCHIVED"),
    production: label("ui.fa30c2b4cb", "已上线", "Live"),
    building: label("ui.556441e259", "构建中", "Building"),
    completed: label("ui.e99b48a29b", "已完成", "Completed"),
    running: label("ui.22133c81a1", "实验中", "Running"),
    "to-read": label("ui.204508c457", "阅读入口", "Reading guide"),
    published: label("ui.176a2eb4eb", "已发布", "Published"),
  };
}

// Detail bodies are needed only on their own route. Keep all discovery,
// relationship and filtering metadata in the shared index.
const detailFields = new Set([
  "localization",
  // Summaries already have locale-resolved title/description. These are read
  // only by the complete detail view, which is retained below.
  "titleTw",
  "descriptionTw",
  "repo",
  "demo",
  "provenance",
  "paper",
  "journeyLab",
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
  const daily = route.startsWith("news/daily/");
  const summary = (entry: ContentEntry): ContentEntry => {
    if (entry.href === href) return entry;
    // On daily pages the catalogue only supplies the three search suggestions.
    if (daily) {
      const {
        id,
        type,
        status,
        title,
        description,
        href,
        locale,
        sourceLocale,
        date,
        articleKind,
        translationStatus,
      } = entry;
      return {
        id,
        type,
        status,
        title,
        description,
        href,
        locale,
        sourceLocale,
        date,
        articleKind,
        translationStatus,
      };
    }
    return Object.fromEntries(
      Object.entries(entry).filter(([key]) => !detailFields.has(key)),
    ) as unknown as ContentEntry;
  };
  const entries = index.entries.map(summary);
  const byId = new Map(entries.map((entry) => [entry.id, entry]));
  return {
    ...data,
    "radar-pages": { preview: [] },
    "content-index": {
      entries,
      // Preserve order and reuse references so React Flight serializes each
      // entry once instead of duplicating the entire activity index per page.
      activity: index.activity.map(
        (entry) => byId.get(entry.id) || summary(entry),
      ),
    },
  };
}

const directoryTypes: Record<string, readonly ContentType[]> = {
  projects: ["project"],
  labs: ["lab"],
  notes: ["note"],
  build: ["project", "lab"],
  reading: ["note", "doc", "blog"],
  changelog: ["note", "doc", "blog"],
  blog: ["blog"],
};

// Search loads its full index on demand. Its empty state uses the latest three
// writing entries alongside the discovery links needed by the current page.
export function pageGlobalData(
  data: GlobalData,
  locale: Locale,
  route: string,
  document: ClientDocument | null,
  signals: RadarSignal[] = [],
): GlobalData {
  const entries = data["content-index"].entries;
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
  const learning = route === "learning" || route === "research";
  const landing = document?.frontMatter.landing;
  const article =
    document && !landing && ["docs", "blog"].includes(document.kind);
  // DiscoveryCompass on Build can cycle through the full writing catalogue.
  const writing = writingEntries(entries);
  const selected = new Set<string>(
    (route === "articles" || route === "build"
      ? writing
      : writing.slice(0, 3)
    ).map((e: ContentEntry) => e.id),
  );
  if (learning) {
    // Launchpad entry points and the prerequisites/evidence shown on any step.
    for (const track of tracks) {
      const first = track.steps.find(
        (step) => step.id === track.chapters[0]?.steps[0],
      );
      if (first?.doc) selected.add("doc:" + first.doc);
    }
    for (const step of data["learning-index"].entries) {
      for (const id of [...(step.prerequisites || []), ...(step.related || [])])
        selected.add(id);
    }
  }
  if (landing) {
    const domain = route.split("/")[1];
    const track = tracks.find((track) => track.domain === domain);
    // SeriesEntry can start with an article outside its topic, e.g. RAG.
    for (const step of track?.steps || [])
      if (step.doc) selected.add("doc:" + step.doc);
    if (track)
      selected.add(
        "doc:" + (track.synthesisDoc || domain + "/" + track.synthesis),
      );
    for (const entry of entries)
      if (entry.domain === domain || entry.type === "project")
        selected.add(entry.id);
  } else if (!document && !detail) {
    const types = directoryTypes[route.startsWith("blog/") ? "blog" : route];
    if (types)
      for (const entry of entries)
        if (types.includes(entry.type)) selected.add(entry.id);
  }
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
  // Scope first so a daily page need not clone the entire catalogue.
  return clientGlobalData(
    {
      ...(route === "" && {
        resumeLinks: Object.fromEntries(
          data["learning-index"].entries.map(({ stepId, permalink }) => [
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
        activity: route === "timeline" ? data["content-index"].activity : [],
      },
      // Keep every available step so ordinals, progress and the recommended
      // next article use the exact same sequence as the learning page.
      "learning-index": {
        entries: learning
          ? data["learning-index"].entries
          : data["learning-index"].entries
              .filter(({ stepId }) => readingSteps.has(stepId))
              .map(({ stepId, title, permalink }) => ({
                stepId,
                title,
                permalink,
              })),
      },
      "radar-pages": { preview: [] },
    },
    locale,
    route,
  );
}

export function pageSignals(
  items: RadarSignal[],
  route: string,
): RadarSignal[] {
  if (route.startsWith("radar/weekly/"))
    return items
      .filter((item) => isoWeek(item.publishedAt) === route.split("/").pop())
      .map(
        ({
          searchText: _search,
          parserVersion: _parser,
          relevanceReason: _reason,
          originalSummary: _original,
          tags: _tags,
          feedContentUrl: _content,
          ...entry
        }) => entry,
      );
  if (route.startsWith("news/daily/"))
    return items
      .filter((item) => item.collectedAt.startsWith(route.split("/").pop()!))
      .map(
        ({
          id,
          title,
          summary,
          url,
          sourceId,
          sourceName,
          publishedAt,
          collectedAt,
          originalPublication,
          sourceType,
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
          originalPublication,
          sourceType,
          locale,
          translationStatus,
        }),
      );
  // Reading signals use the browser's saved IDs after hydration.
  if (/^docs\/(ai-apps|llm|embodied-ai)$/.test(route))
    return items
      .filter((item) => item.category === route.split("/")[1])
      .sort((a, b) => b.publishedAt.localeCompare(a.publishedAt))
      .slice(0, 3);
  return route === "radar" ? items.slice(0, firstPageSize) : [];
}
