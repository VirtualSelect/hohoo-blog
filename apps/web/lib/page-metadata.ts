import type { Metadata } from "next";
import {
  locales,
  type Locale,
  type Messages,
  type SiteContent,
} from "./site-types.ts";
import { brandShareImage, profileShareImage } from "./brand.ts";
import { profileMetadata } from "./profile.ts";
import { localizedPath } from "./navigation.ts";

// Keep the sitemap and alternate links in sync. A translated title and a
// notice linking to the original post don't constitute a translated article.
export function isIndexable(data: SiteContent, route: string) {
  if (!data.routes.includes(route)) return false;
  const doc = data.documents.find((d) => d.route === route);
  if (doc?.frontMatter.landing) return true;
  if (doc?.sourceFallback) return false;
  const url = localizedPath(data.locale, route);
  const entry = data.globalData["content-index"].entries.find(
    (e) => e.href === url,
  );
  return entry?.translationStatus !== "MISSING";
}

function sectionCopy(route: string, locale: Locale, messages: Messages) {
  const t = (zh: string, en: string, tw: string) =>
    locale === "en" ? en : locale === "zh-TW" ? tw : zh;
  const day = /^news\/daily\/(\d{4}-\d{2}-\d{2})$/.exec(route)?.[1];
  if (day)
    return {
      title: t("AI 雷达日报", "AI Radar daily", "AI 雷達日報") + " · " + day,
      description: t(
        "查看当天收录的外部 AI 资讯、来源摘录和原文链接。",
        "Explore the day's AI signals with source excerpts and original links.",
        "查看當天收錄的外部 AI 資訊、來源摘錄和原文連結。",
      ),
    };
  const week = /^radar\/weekly\/(\d{4}-W\d{2})$/.exec(route)?.[1];
  if (week)
    return {
      title: t("AI 雷达周报", "AI Radar weekly", "AI 雷達週報") + " · " + week,
      description: t(
        "按主题回看 " + week + " 的外部 AI 资讯、来源摘录与阅读链接。",
        "Explore AI signals for " +
          week +
          " by topic, with source excerpts and reading links.",
        "按主題回顧 " + week + " 的外部 AI 資訊、來源摘錄與閱讀連結。",
      ),
    };

  const titles: Record<string, string> = {
    explore: t("博客首页", "Blog home", "部落格首頁"),
    articles: t("文章", "Writing", "文章"),
    journey: messages["journey.title"]?.message || "AI Journey",
    "journey/virtual-lab":
      messages["journey.virtual.title"]?.message || "Virtual Lab",
    learning: t("学习路线", "Learning", "學習路線"),
    build: t("实践", "Build", "實作"),
    radar: t("AI 雷达", "AI Radar", "AI 雷達"),
    "radar/weekly": t(
      "AI 雷达周报归档",
      "AI Radar weekly archive",
      "AI 雷達週報歸檔",
    ),
    about: t("关于 Hohoo", "About Hohoo", "關於 Hohoo"),
    projects: t("项目", "Projects", "專案"),
    labs: t("实验", "Labs", "實驗"),
    notes: t("知识与阅读", "Knowledge and reading", "知識與閱讀"),
    papers: t("论文", "Papers", "論文"),
    reading: t("阅读清单", "Reading list", "閱讀清單"),
    research: t("学习路线", "Learning paths", "學習路線"),
    timeline: t("学习活动", "Learning activity", "學習活動"),
    now: t("近况", "Now", "近況"),
    subscribe: t("RSS 订阅", "RSS subscriptions", "RSS 訂閱"),
    changelog: t("站点演进", "Site evolution", "網站演進"),
    blog: t("随笔", "Journal", "隨筆"),
    "blog/archive": t("随笔归档", "Journal archive", "隨筆歸檔"),
    "blog/tags": t("随笔标签", "Journal tags", "隨筆標籤"),
    "blog/tags/blog": t(
      "随笔标签 · blog",
      "Journal tag · blog",
      "隨筆標籤 · blog",
    ),
  };
  const descriptions: Record<string, string | undefined> = {
    explore: t(
      "按方向探索 Hohoo 的 AI 学习路线、最近文章、项目与实验。",
      "Browse Hohoo’s AI learning paths, latest writing, projects and experiments by topic.",
      "依主題探索 Hohoo 的 AI 學習路線、近期文章、專案與實驗。",
    ),
    articles: t(
      "按主题和类型查找教程、实验复盘与技术笔记。",
      "Find tutorials, experiment reports and technical notes by topic and format.",
      "依主題和類型查找教學、實驗回顧與技術筆記。",
    ),
    journey: messages["journey.intro"]?.message,
    "journey/virtual-lab": messages["journey.virtual.intro"]?.message,
    learning: t(
      "沿 AI 应用、大语言模型、具身智能和 RAG 四条路线逐步学习。",
      "Follow learning paths in AI applications, language models, embodied AI and RAG.",
      "沿著 AI 應用、大型語言模型、具身智慧和 RAG 四條路線逐步學習。",
    ),
    build: t(
      "从项目进入实验、源码和复现步骤。",
      "Explore projects, experiments, source code and reproduction steps.",
      "從專案進入實驗、原始碼和重現步驟。",
    ),
    radar: t(
      "浏览外部 AI 资讯、来源摘录和原文链接，查阅模型与工具发布记录。",
      "Browse external AI signals, source excerpts, original links and model and tool releases.",
      "瀏覽外部 AI 資訊、來源摘錄和原文連結，查閱模型與工具發布紀錄。",
    ),
    "radar/weekly": t(
      "按周查阅 AI 雷达收录的外部资讯与原始来源。",
      "Browse weekly collections of AI signals and their original sources.",
      "按週查閱 AI 雷達收錄的外部資訊與原始來源。",
    ),
    about: t(
      "认识 Hohoo，了解我如何通过大模型应用、检索实验和 MuJoCo 仿真学习 AI。",
      "Meet Hohoo and see how I explore AI through language model applications, retrieval experiments and MuJoCo simulations.",
      "認識 Hohoo，瞭解我如何透過大型語言模型應用、檢索實驗和 MuJoCo 模擬學習 AI。",
    ),
    projects: t(
      "探索 Hohoo 的大模型应用、具身智能仿真与博客检索项目。",
      "Explore Hohoo’s projects in language model applications, embodied AI and blog search.",
      "探索 Hohoo 的大型語言模型應用、具身智慧模擬與部落格搜尋專案。",
    ),
    labs: t(
      "查阅实验问题、对照方法、复现材料与失败案例。",
      "Explore research questions, controls, reproduction materials and failure cases.",
      "查閱實驗問題、對照方法、重現資料與失敗案例。",
    ),
    notes: t(
      "查阅学习路线、论文导引和本站的短笔记。",
      "Browse learning paths, paper guides and short notes from the site.",
      "查閱學習路線、論文導讀和本站的短筆記。",
    ),
    papers: t(
      "查看 AI 论文、原文链接与阅读进度。",
      "Explore AI papers, original links and reading progress.",
      "查看 AI 論文、原文連結與閱讀進度。",
    ),
    reading: t(
      "查看在此设备上收藏的资讯、论文、文章与笔记。",
      "Return to signals, papers, articles and notes saved on this device.",
      "查看在此裝置上收藏的資訊、論文、文章與筆記。",
    ),
    timeline: t(
      "按日期回看已发布的文章、笔记、实验、项目与周汇总。",
      "Browse published articles, notes, experiments, projects, and weekly digests by date.",
      "按日期回顧已發表的文章、筆記、實驗、專案與每週彙整。",
    ),
    now: t(
      "了解 Hohoo 最近在构建、学习、阅读和探索的内容。",
      "See what Hohoo is building, learning, reading and exploring.",
      "瞭解 Hohoo 最近在建置、學習、閱讀和探索的內容。",
    ),
    subscribe: t(
      "在 RSS 阅读器中分别订阅本站文章与 AI 雷达资讯。",
      "Subscribe to writing and AI Radar separately in your RSS reader.",
      "在 RSS 閱讀器中分別訂閱本站文章與 AI 雷達資訊。",
    ),
    changelog: t(
      "回看站点功能、内容更新与修订记录。",
      "Review site features, content updates and revisions.",
      "回顧網站功能、內容更新與修訂紀錄。",
    ),
    blog: t(
      "阅读 Hohoo 的个人随笔与学习回顾。",
      "Read Hohoo’s personal essays and reflections on learning.",
      "閱讀 Hohoo 的個人隨筆與學習回顧。",
    ),
    "blog/archive": t(
      "按时间回看 Hohoo 的个人随笔。",
      "Browse Hohoo’s journal entries by date.",
      "依時間回顧 Hohoo 的個人隨筆。",
    ),
    "blog/tags": t(
      "按标签查找 Hohoo 的个人随笔。",
      "Find Hohoo’s journal entries by tag.",
      "依標籤查找 Hohoo 的個人隨筆。",
    ),
    "blog/tags/blog": t(
      "查看带有 blog 标签的个人随笔。",
      "Browse journal entries tagged blog.",
      "查看帶有 blog 標籤的個人隨筆。",
    ),
  };
  return {
    title: titles[route] || "Hohoo's AI Lab",
    description:
      descriptions[route === "research" ? "learning" : route] ||
      t(
        "Hohoo 的 AI 学习笔记、项目和可复现实验。",
        "Hohoo’s AI learning notes, projects and reproducible experiments.",
        "Hohoo 的 AI 學習筆記、專案和可重現的實驗。",
      ),
  };
}

export function pageMetadata(
  locale: Locale,
  route: string,
  getContent: (locale: Locale) => SiteContent,
  messages: Messages,
): Metadata {
  const data = getContent(locale);
  const url = localizedPath(locale, route);
  const entry = data.globalData["content-index"].entries.find(
    (e) => e.href === url,
  );
  const doc = data.documents.find((d) => d.route === route);
  const shareImage = route === "" ? profileShareImage : brandShareImage;
  // A curated radar digest can share a route pattern with the automated archive.
  const copy =
    route === ""
      ? profileMetadata[locale]
      : doc?.kind === "news/daily"
        ? sectionCopy(route, locale, messages)
        : doc?.metadata || entry || sectionCopy(route, locale, messages);
  const { title, description } = copy;
  const available = locales.filter((l) => isIndexable(getContent(l), route));
  const languages = Object.fromEntries(
    available.map((l) => [l, localizedPath(l, route)]),
  );
  if (languages["zh-CN"]) languages["x-default"] = languages["zh-CN"];
  const untranslated = !available.includes(locale);
  const canonical = untranslated ? languages["zh-CN"] || url : url;
  return {
    title: route === "" ? { absolute: title } : title,
    description,
    alternates: { canonical, languages },
    ...(untranslated ? { robots: { index: false, follow: true } } : {}),
    openGraph: {
      title,
      description,
      url: canonical,
      locale,
      type: doc ? "article" : "website",
      siteName: "Hohoo's AI Lab",
      images: [shareImage],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [shareImage.url],
    },
  };
}
