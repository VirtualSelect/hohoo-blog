"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSite } from "../runtime/context";
import { useText } from "./Shell";
import Translate from "../runtime/Translate";
import Link from "../runtime/Link";
import { searchEntries, titleSearchSources } from "@site/src/utils/search.mjs";
import { writingEntries } from "@site/src/utils/localization.cjs";
import { uiLabel } from "@site/src/utils/ui-labels";
import WritingKind from "@site/src/components/WritingKind";
import dynamic from "next/dynamic";
import { readSearchDraft, rememberSearchDraft } from "../lib/search-memory.mjs";
import { inspectPassageQuery } from "../lib/section-search-scope.mjs";
import { loadTitleIndex } from "../lib/search-index.mjs";
const PassageSearch = dynamic(() => import("./PassageSearch"));

function useTitleIndex(enabled, locale, siteUrl) {
  const [result, setResult] = useState(null);
  const key = siteUrl || locale;
  const current = enabled && result?.key === key ? result : null;
  const pending = enabled && !current;
  useEffect(() => {
    if (!pending) return;
    const controller = new AbortController();
    let active = true;
    const timer = setTimeout(() => controller.abort(), 12000);
    loadTitleIndex(locale, siteUrl, controller.signal)
      .then((rows) => {
        if (active) setResult({ key, rows });
      })
      .catch(() => {
        if (active) setResult({ key, error: true });
      })
      .finally(() => clearTimeout(timer));
    return () => {
      active = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [pending, locale, key, siteUrl]);
  return {
    rows: current?.rows || [],
    pending,
    error: current?.error,
    retry: () => setResult(null),
  };
}

export default function Search({ onClose }) {
  const { searchUrl, globalData, locale } = useSite(),
    t = useText(),
    ref = useRef(null),
    bodyRef = useRef(null),
    [draft, setDraft] = useState(() => readSearchDraft(locale));
  const { query, mode } = draft;
  const sources = titleSearchSources(mode === "titles" ? query : "");
  const site = useTitleIndex(sources.site, locale, searchUrl);
  const matches = searchEntries(site.rows, query);
  // Site entries always precede signals. When they fill the results, the
  // radar index cannot contribute a visible row.
  const radar = useTitleIndex(
    sources.radar && !site.pending && matches.length < 18,
    locale,
  );
  const pending = site.pending || radar.pending;
  const failed = site.error || radar.error;
  useEffect(() => {
    const d = ref.current;
    const focusQuery = () => {
      const input = d.querySelector("input");
      input?.focus({ preventScroll: true });
      input?.select();
    };
    const key = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        focusQuery();
      }
    };
    d.showModal();
    focusQuery();
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      d.close();
    };
  }, []);
  function updateDraft(changes) {
    const next = { ...draft, ...changes };
    setDraft(next);
    rememberSearchDraft(locale, next);
    if (bodyRef.current) bodyRef.current.scrollTop = 0;
  }
  function clearSearch() {
    updateDraft({ query: "", mode: "titles" });
    ref.current?.querySelector("input")?.focus({ preventScroll: true });
  }
  const passageScope = mode === "passages" ? inspectPassageQuery(query) : null;
  const unsupportedTypes = passageScope?.unsupportedTypes ?? [];
  function removeUnsupportedTypes() {
    updateDraft({ query: passageScope.queryWithoutUnsupportedTypes });
    ref.current?.querySelector("input")?.focus({ preventScroll: true });
  }
  const hasQuery = Boolean(query.trim());
  const results = hasQuery
    ? [...matches, ...searchEntries(radar.rows, query)].slice(0, 18)
    : writingEntries(globalData["content-index"].entries).slice(0, 3);
  function closeSearch() {
    ref.current?.close();
    onClose();
  }
  return (
    <dialog
      ref={ref}
      className="lab-search"
      aria-labelledby="search-title"
      onCancel={(e) => {
        e.preventDefault();
        closeSearch();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) closeSearch();
      }}
    >
      <div className="search-panel">
        <div className="search-controls">
          <header>
            <h2 id="search-title">
              {t("搜索知识与实践", "Search the Lab", "搜尋知識與實作")}
            </h2>
            <button
              onClick={closeSearch}
              aria-label={t("关闭", "Close", "關閉")}
            >
              Esc ×
            </button>
          </header>
          <label htmlFor="lab-query">
            {mode === "passages"
              ? t(
                  "输入正文关键词，支持 topic:llm、type:doc 筛选",
                  "Search article text; filters: topic:llm, type:doc",
                  "輸入正文關鍵字，支援 topic:llm、type:doc 篩選",
                )
              : t(
                  "搜索标题、摘要，支持 type:paper 等筛选",
                  "Search titles and summaries; try type:paper",
                  "搜尋標題、摘要，支援 type:paper 等篩選",
                )}
          </label>
          <div className="search-query-row">
            <input
              id="lab-query"
              autoFocus
              maxLength={180}
              value={query}
              onChange={(e) => updateDraft({ query: e.target.value })}
              aria-describedby={
                unsupportedTypes.length
                  ? "search-memory-note search-filter-note"
                  : "search-memory-note"
              }
              placeholder={t(
                "想了解什么？",
                "What are you looking for?",
                "想瞭解什麼？",
              )}
            />
            <button type="button" onClick={clearSearch} disabled={!query}>
              {t("清空", "Clear", "清空")}
            </button>
          </div>
          <p className="search-memory-note" id="search-memory-note">
            {t(
              "暂存搜索，刷新或切换语言会清除。",
              "Kept until refresh or language change.",
              "暫存搜尋，重新整理或切換語言會清除。",
            )}
          </p>
        </div>
        <div
          className="search-results"
          ref={bodyRef}
          role="region"
          aria-label={t(
            "搜索结果与范围",
            "Search results and scope",
            "搜尋結果與範圍",
          )}
          tabIndex={0}
        >
          <div
            className="search-modes"
            role="group"
            aria-label={t("搜索范围", "Search scope", "搜尋範圍")}
          >
            <button
              aria-pressed={mode === "titles"}
              onClick={() => updateDraft({ mode: "titles" })}
            >
              {t("标题与摘要", "Titles & summaries", "標題與摘要")}
            </button>
            <button
              aria-pressed={mode === "passages"}
              onClick={() => updateDraft({ mode: "passages" })}
            >
              {t("正文段落", "Article passages", "正文段落")}
            </button>
          </div>
          <p
            className="search-filter-note"
            id="search-filter-note"
            role="status"
          >
            {unsupportedTypes.length > 0 && (
              <>
                {t(
                  "正文只收录教程和随笔，以下类型筛选不适用。",
                  "Passages cover tutorials and essays. These type filters don’t apply.",
                  "正文只收錄教學與隨筆，以下類型篩選不適用。",
                )}{" "}
                <code>
                  {unsupportedTypes.map((type) => `type:${type}`).join(" · ")}
                </code>
              </>
            )}
          </p>
          {unsupportedTypes.length > 0 && (
            <button
              className="search-filter-clear"
              type="button"
              onClick={removeUnsupportedTypes}
            >
              {t(
                "移除不适用的筛选",
                "Remove inapplicable filters",
                "移除不適用的篩選",
              )}
            </button>
          )}
          {passageScope ? (
            !passageScope.onlyUnsupportedTypes && (
              // Commit the mode switch immediately, even when the first
              // keystroke arrives before the passage chunk has loaded.
              <Suspense
                fallback={
                  <p role="status">
                    {t(
                      "正在加载正文检索…",
                      "Loading passage search…",
                      "正在載入正文檢索…",
                    )}
                  </p>
                }
              >
                <PassageSearch
                  query={query}
                  hasKeywords={passageScope.hasKeywords}
                  onClose={closeSearch}
                />
              </Suspense>
            )
          ) : (
            <>
              {!hasQuery && (
                <div className="search-start">
                  <p className="eyebrow">
                    {t("从这里开始", "Start here", "從這裡開始")}
                  </p>
                  <div className="inline-links">
                    <Link to="/learning" onClick={closeSearch}>
                      {t("学习路线", "Learning paths", "學習路線")} →
                    </Link>
                    <Link to="/build" onClick={closeSearch}>
                      {t("项目与实验", "Projects & labs", "專案與實驗")} →
                    </Link>
                    <Link to="/radar" onClick={closeSearch}>
                      {t("AI 雷达", "AI Radar", "AI 雷達")} →
                    </Link>
                  </div>
                  <p className="eyebrow">
                    {t("最近发布", "Recent writing", "最近發佈")}
                  </p>
                </div>
              )}
              <p className="hh-meta" role="status">
                {hasQuery && !pending && !failed
                  ? t(
                      `显示 ${results.length} 条结果（最多 18 条）`,
                      `Showing ${results.length} results (up to 18)`,
                      `顯示 ${results.length} 條結果（最多 18 條）`,
                    )
                  : ""}
              </p>
              <div>
                {pending && (
                  <p role="status">
                    {t(
                      "正在加载搜索索引…",
                      "Loading search…",
                      "正在載入搜尋索引…",
                    )}
                  </p>
                )}
                {failed && (
                  <p role="status">
                    <button
                      onClick={() => {
                        if (site.error) site.retry();
                        if (radar.error) radar.retry();
                      }}
                    >
                      {site.error && radar.error
                        ? t(
                            "搜索加载失败，重试",
                            "Search unavailable. Retry",
                            "搜尋載入失敗，重試",
                          )
                        : site.error
                          ? t(
                              "站内内容索引加载失败，重试",
                              "Site index unavailable. Retry",
                              "站內內容索引載入失敗，重試",
                            )
                          : t(
                              "AI 雷达索引加载失败，重试",
                              "AI Radar index unavailable. Retry",
                              "AI 雷達索引載入失敗，重試",
                            )}
                    </button>
                  </p>
                )}
                {hasQuery && !pending && !failed && !results.length ? (
                  <p className="empty">
                    {t(
                      "没有匹配的内容，试试其他关键词。",
                      "No matches. Try another keyword.",
                      "沒有符合的內容，試試其他關鍵字。",
                    )}
                  </p>
                ) : (
                  results.map((e) => (
                    <Link
                      onClick={closeSearch}
                      className="search-result"
                      key={e.id}
                      to={e.href}
                    >
                      <span className="eyebrow">
                        {e.type === "profile" ? (
                          t("作者", "Author", "作者")
                        ) : e.type === "workshop" ? (
                          t("交互实验", "Interactive exercise", "互動實驗")
                        ) : e.type === "learning" ? (
                          <Translate id="journey.roadmapLabel" />
                        ) : ["doc", "blog", "note", "paper"].includes(
                            e.type,
                          ) ? (
                          <WritingKind entry={e} />
                        ) : (
                          uiLabel(e.type.toUpperCase())
                        )}
                      </span>
                      <strong>{e.title}</strong>
                      <small>{e.description}</small>
                    </Link>
                  ))
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </dialog>
  );
}
