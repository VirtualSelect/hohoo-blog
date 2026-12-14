"use client";
import { useEffect, useRef, useState } from "react";
import { radarDateTime } from "@site/src/utils/radar-date.mjs";
import { sourceArticleUrl } from "@site/src/utils/radar-content.mjs";
import { localizedNews } from "@site/src/utils/news-locale.mjs";
import { domains } from "@site/src/utils/radar.cjs";
import { uiLabel } from "@site/src/utils/ui-labels";
import RadarItem from "@site/src/components/RadarItem";
import { useNewsReading } from "@site/src/components/ReadingActions";
import {
  readRadarDesk,
  radarDeskUrl,
  signalFromHash,
} from "../lib/radar-desk.mjs";
import {
  signalDays,
  adjacentSignal,
  firstUnreadSignal,
  milestoneType,
  readRadarSection,
} from "../lib/radar-flow.mjs";
import { useSite } from "../runtime/context";
import Link from "../runtime/Link";
import { useText } from "./Shell";
import useRadarArchive from "./useRadarArchive";
import RadarPractice, { practiceIds } from "./RadarPractice";
import RadarEdition, { RadarMasthead } from "./RadarEdition";
import { firstPageSize } from "../lib/radar-archive.mjs";

const defaults = {
  query: "",
  domain: "all",
  source: "all",
  inbox: "all",
  order: "latest",
};
export default function Radar() {
  const { items: initial, radarArchive, locale } = useSite();
  const t = useText();
  const reading = useNewsReading();
  const [filters, setFilters] = useState(defaults);
  const [collectionView, setCollectionView] = useState("news");
  const [selectedId, setSelectedId] = useState(null);
  const [readerOpen, setReaderOpen] = useState(false);
  const [limit, setLimit] = useState(firstPageSize);
  const listFocus = useRef(null),
    edition = useRef(null),
    frontButton = useRef(null),
    practiceButton = useRef(null),
    archiveSearch = useRef(null),
    resetFilters = useRef(null),
    reader = useRef(null),
    pendingMore = useRef(false),
    returnFocus = useRef(null),
    opener = useRef(null),
    browseScroll = useRef(0);
  const active =
    filters.query ||
    filters.domain !== "all" ||
    filters.source !== "all" ||
    filters.inbox !== "all" ||
    filters.order !== "latest";
  const { filtered, selected, visible, resultCount, status, retry, waiting } =
    useRadarArchive(initial, radarArchive, {
      active,
      filters,
      reading,
      collection: collectionView,
      practiceIds,
      selectedId,
      limit,
    });
  const selectedIndex = filtered.findIndex((i) => i.id === selectedId);
  const outsideResults = selected && selectedIndex === -1;
  const sources = radarArchive.sources;
  const rss = (locale === "zh-CN" ? "" : "/" + locale) + "/radar/rss.xml";

  useEffect(() => {
    function restore() {
      setCollectionView(readRadarSection(location.search));
      setFilters(
        readRadarDesk(
          location.search,
          domains,
          sources.map(([id]) => id),
        ),
      );
      const id = signalFromHash(location.hash);
      if (!id) returnFocus.current = opener.current;
      setSelectedId(id);
      setReaderOpen(Boolean(id));
    }
    restore();
    window.addEventListener("popstate", restore);
    window.addEventListener("hashchange", restore);
    return () => {
      window.removeEventListener("popstate", restore);
      window.removeEventListener("hashchange", restore);
    };
  }, [sources]);
  useEffect(() => {
    if (!readerOpen) return;
    reader.current?.focus({ preventScroll: true });
    reader.current?.scrollIntoView({ block: "start", behavior: "instant" });
  }, [selected?.id, readerOpen]);
  useEffect(() => {
    if (readerOpen || waiting || !returnFocus.current) return;
    const target = frontButton.current?.getClientRects().length
      ? frontButton.current
      : listFocus.current?.querySelector(
          `[data-signal="${returnFocus.current}"]`,
        ) || document.getElementById("radar-query");
    target?.focus({ preventScroll: true });
    window.scrollTo({ top: browseScroll.current, behavior: "instant" });
    returnFocus.current = null;
    frontButton.current = null;
  }, [readerOpen, waiting]);
  useEffect(() => {
    if (!pendingMore.current || status === "loading") return;
    pendingMore.current = false;
    listFocus.current
      ?.querySelector("button[data-more-start]")
      ?.focus({ preventScroll: true });
  }, [limit, status]);
  function update(next, replace = false) {
    const value = { ...filters, ...next };
    setFilters(value);
    setSelectedId(null);
    setReaderOpen(false);
    setLimit(firstPageSize);
    opener.current = null;
    returnFocus.current = null;
    const url = radarDeskUrl(location.href, value);
    if (url !== location.pathname + location.search + location.hash)
      history[replace ? "replaceState" : "pushState"](history.state, "", url);
    // Removing or restoring the front page must not scroll the search field
    // out of view while someone is entering or clearing a query.
    if (document.activeElement === archiveSearch.current)
      requestAnimationFrame(() => {
        const input = archiveSearch.current;
        if (!input || input !== document.activeElement) return;
        const rect = input.getBoundingClientRect();
        if (rect.top < 110 || rect.bottom > window.innerHeight - 90)
          input.scrollIntoView({ block: "center", behavior: "instant" });
      });
  }
  function open(item, replace = false) {
    if (!item) return;
    if (!readerOpen) {
      frontButton.current = edition.current?.contains(document.activeElement)
        ? document.activeElement
        : null;
      opener.current = item.id;
      browseScroll.current = window.scrollY;
    }
    setSelectedId(item.id);
    setReaderOpen(true);
    const hash = "#signal-" + item.id;
    if (location.hash !== hash)
      history[replace ? "replaceState" : "pushState"](
        history.state,
        "",
        location.pathname + location.search + hash,
      );
  }
  function closeReader() {
    returnFocus.current = opener.current || selectedId;
    setReaderOpen(false);
    setSelectedId(null);
    history.replaceState(
      history.state,
      "",
      location.pathname + location.search,
    );
  }
  function move(direction) {
    if (waiting) return;
    open(adjacentSignal(filtered, selectedId, direction), true);
  }
  function chooseCollection(value) {
    setCollectionView(value);
    setReaderOpen(false);
    setSelectedId(null);
    setLimit(firstPageSize);
    opener.current = null;
    returnFocus.current = null;
    const url = new URL(location.href);
    url.hash = "";
    if (value !== "news") url.searchParams.set("section", value);
    else url.searchParams.delete("section");
    history.pushState(history.state, "", url.pathname + url.search);
  }
  const more = resultCount > limit;
  function searchArchive() {
    if (readerOpen) closeReader();
    returnFocus.current = null;
    requestAnimationFrame(() => {
      const input = archiveSearch.current;
      input?.focus({ preventScroll: true });
      input?.scrollIntoView({ block: "center", behavior: "instant" });
    });
  }
  function browseBy(next) {
    update(next);
    requestAnimationFrame(() => {
      resetFilters.current?.focus({ preventScroll: true });
      archiveSearch.current
        ?.closest(".flow-tools")
        ?.scrollIntoView({ block: "start", behavior: "instant" });
    });
  }
  return (
    <main
      className="radar-flow"
      data-collection={collectionView}
      data-mode={readerOpen ? "focus" : "browse"}
    >
      <RadarMasthead
        latest={initial[0]?.publishedAt}
        search={searchArchive}
        rss={rss}
      />
      <nav
        className="flow-sections"
        aria-label={t("资讯模块", "News collections", "資訊模組")}
      >
        <button
          aria-pressed={collectionView === "news"}
          onClick={() => chooseCollection("news")}
        >
          {t("精选动态", "Selected signals", "精選動態")}
        </button>
        <button
          aria-pressed={collectionView === "milestones"}
          onClick={() => chooseCollection("milestones")}
        >
          {t("AI 大事记", "AI milestones", "AI 大事記")}
        </button>
        <button
          ref={practiceButton}
          aria-pressed={collectionView === "practice"}
          onClick={() => chooseCollection("practice")}
        >
          {t("本站实践", "In practice", "本站實踐")}
        </button>
        <Link to="/radar/weekly">
          {t("每周回顾", "Weekly archive", "每週回顧")} ↗
        </Link>
      </nav>
      {initial.length > 0 && !active && collectionView === "news" && (
        <div hidden={readerOpen} ref={edition}>
          <RadarEdition
            reading={reading}
            open={open}
            filter={browseBy}
            practice={() => {
              chooseCollection("practice");
              practiceButton.current?.focus();
            }}
          />
        </div>
      )}
      {collectionView === "milestones" && (
        <p className="flow-collection-note">
          {t(
            "按来源标题筛选模型、工具和具身技术发布。分组日期取自 AIHOT，原公告日期单独标注。",
            "Model, tool and robotics releases selected by source headline. Groups use AIHOT dates. Each entry shows the original announcement date when known.",
            "依來源標題篩選模型、工具和具身技術發佈。分組日期取自 AIHOT，原公告日期另行標示。",
          )}
        </p>
      )}
      {collectionView === "practice" && (
        <p className="flow-collection-note">
          {t(
            "从一条外部资讯出发，对照本站已有的代码、实验和反例。打开资讯可查看具体的阅读问题。",
            "Explore related code, experiments and counterexamples from this site. Open a signal for a question to investigate.",
            "從一則外部資訊出發，對照本站既有的程式碼、實驗與反例。開啟資訊可查看具體的閱讀問題。",
          )}
        </p>
      )}
      <details className="flow-method">
        <summary className="flow-caption">
          <span>
            {t(
              "外部资讯 · 收录说明",
              "External news · Collection details",
              "外部資訊 · 收錄說明",
            )}
          </span>
          {radarArchive.lastCollected && (
            <span>
              {t("最近收录", "Latest addition", "最近收錄")}{" "}
              <time dateTime={radarArchive.lastCollected}>
                {radarDateTime(radarArchive.lastCollected)} UTC+8
              </time>
            </span>
          )}
        </summary>
        {radarArchive.snapshot.latestFeedPublishedAt && (
          <p>
            {t(
              "已收录资讯中最近的 AIHOT 发布时间",
              "Latest AIHOT publication in this archive",
              "已收錄資訊中最近的 AIHOT 發佈時間",
            )}{" "}
            <time dateTime={radarArchive.snapshot.latestFeedPublishedAt}>
              {radarDateTime(radarArchive.snapshot.latestFeedPublishedAt)} UTC+8
            </time>
          </p>
        )}
        <p>
          {t(
            `“最近收录”记录本站新增条目的时间。每日按 UTC 最多收录 ${radarArchive.snapshot.dailyLimit} 条。相关性筛选与去重后可能没有新增。请在采集运行记录中查看来源检查、跳过或失败的情况。`,
            `“Latest addition” shows when new records entered this archive. We accept up to ${radarArchive.snapshot.dailyLimit} items per UTC day. Filtering and deduplication can leave no new items. See collection runs for source checks, skipped runs and failures.`,
            `「最近收錄」記錄本站新增條目的時間。每日依 UTC 最多收錄 ${radarArchive.snapshot.dailyLimit} 條。相關性篩選與去重後可能沒有新增。請在採集執行紀錄中查看來源檢查、跳過或失敗的情況。`,
          )}
        </p>
        <p>
          {t(
            "外部资讯保留原始出处与摘要标记。收录不代表本站已核验或认同。原公告、聚合发布与本站收录日期可在详情中查看。巡航时由你手动标记已读。",
            "External signals retain source and summary labels. Inclusion does not imply verification or endorsement. Open a signal to compare announcement, publication and collection dates. You mark items as read manually.",
            "外部資訊保留原始出處與摘要標記。收錄不代表本站已核實或認同。原公告、聚合發佈與本站收錄日期可在詳情中查看。巡航時由你手動標記已讀。",
          )}
        </p>
        <p>
          <a href="https://github.com/VirtualSelect/hohoo-blog/actions/workflows/ai-news.yml">
            {t("采集运行记录 ↗", "Collection runs ↗", "採集執行紀錄 ↗")}
          </a>
          {" · "}
          <a href="/radar/snapshot.json">
            {t("资讯数据快照", "News data snapshot", "資訊資料快照")}
          </a>
          {" · "}
          <Link to="/subscribe">{t("订阅", "Subscribe", "訂閱")}</Link>
          {" · "}
          <a href={rss}>RSS</a>
        </p>
      </details>
      <div hidden={readerOpen} className="flow-browse">
        <div className="flow-tools">
          <label className="flow-search" htmlFor="radar-query">
            <span aria-hidden="true">⌕</span>
            <span className="sr-only">
              {t("搜索资讯", "Search signals", "搜尋資訊")}
            </span>
            <input
              ref={archiveSearch}
              id="radar-query"
              type="search"
              value={filters.query}
              onChange={(e) => update({ query: e.target.value }, true)}
              placeholder={t(
                "搜索一个问题、模型或工具",
                "A question, model or tool…",
                "搜尋一個問題、模型或工具",
              )}
            />
          </label>
          <details
            className="flow-options"
            open={
              filters.source !== "all" ||
              filters.order !== "latest" ||
              filters.inbox !== "all"
            }
          >
            <summary>
              {t("筛选", "Filters", "篩選")}
              {(filters.source !== "all" ||
                filters.order !== "latest" ||
                filters.inbox !== "all") &&
                " ·"}
            </summary>
            <div>
              <label>
                {t("阅读状态", "Reading state", "閱讀狀態")}
                <select
                  value={filters.inbox}
                  onChange={(e) => update({ inbox: e.target.value })}
                >
                  <option value="all">{t("全部", "All", "全部")}</option>
                  <option value="unread">{t("未读", "Unread", "未讀")}</option>
                  <option value="saved">
                    {t("已收藏", "Saved", "已收藏")}
                  </option>
                </select>
              </label>
              <label hidden={sources.length < 2}>
                {t("来源", "Source", "來源")}
                <select
                  id="radar-source"
                  value={filters.source}
                  onChange={(e) => update({ source: e.target.value })}
                >
                  <option value="all">
                    {t("全部来源", "All sources", "全部來源")}
                  </option>
                  {sources.map(([id, name]) => (
                    <option value={id} key={id}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("排序", "Sort", "排序")}
                <select
                  id="radar-order"
                  value={filters.order}
                  onChange={(e) => update({ order: e.target.value })}
                >
                  <option value="latest">
                    {t("从新到旧", "Newest first", "從新到舊")}
                  </option>
                  <option value="oldest">
                    {t("从旧到新", "Oldest first", "從舊到新")}
                  </option>
                </select>
              </label>
            </div>
          </details>
        </div>
        <nav
          className="flow-channels"
          aria-label={t("资讯方向", "Signal channels", "資訊方向")}
        >
          {["all", ...domains].map((domain) => (
            <button
              key={domain}
              aria-pressed={filters.domain === domain}
              onClick={() => update({ domain })}
            >
              {domain === "all" ? t("全部", "All", "全部") : uiLabel(domain)}
            </button>
          ))}
        </nav>
        <div className="flow-browsebar">
          <p role="status">
            {waiting
              ? t(
                  status === "error" ? "档案加载失败" : "正在读取档案…",
                  status === "error"
                    ? "Archive unavailable"
                    : "Loading the archive…",
                  status === "error" ? "檔案載入失敗" : "正在讀取檔案…",
                )
              : t(
                  `${resultCount} 条信号 · 当前展开 ${visible.length} 条`,
                  `${resultCount} signals · ${visible.length} shown`,
                  `${resultCount} 條訊號 · 目前展開 ${visible.length} 條`,
                )}
          </p>
          <div>
            {active && (
              <button ref={resetFilters} onClick={() => update(defaults)}>
                {t("清除筛选", "Clear filters", "清除篩選")}
              </button>
            )}
            <button
              className="flow-cruise"
              disabled={waiting || !filtered.length}
              onClick={() => open(firstUnreadSignal(filtered, reading.read))}
            >
              {t("开始巡航", "Start cruising", "開始巡航")}{" "}
              <span aria-hidden="true">↗</span>
            </button>
          </div>
        </div>
        <section
          ref={listFocus}
          className="flow-feed"
          aria-label={t("资讯信号流", "Signal feed", "資訊訊號流")}
          aria-busy={waiting && status !== "error"}
        >
          {signalDays(visible).map(({ day, signals }) => (
            <section key={day} className="flow-day" aria-label={day}>
              <header>
                <time dateTime={day}>{day.slice(5).replace("-", ".")}</time>
                <span>
                  {day.slice(0, 4)} /{" "}
                  {t("AIHOT 发布", "AIHOT DATE", "AIHOT 發佈")}
                </span>
              </header>
              <div className="flow-cards">
                {signals.map((item) => {
                  const copy = localizedNews(item, locale);
                  const original = sourceArticleUrl(item.sourceArticleUrl);
                  const sourceLabel = original
                    ? t("原始报道", "Original report", "原始報導")
                    : t("来源页", "Source page", "來源頁");
                  return (
                    <article
                      className="flow-card"
                      key={item.id}
                      data-read={reading.read.includes(item.id)}
                    >
                      <div className="flow-card-meta">
                        <span>
                          {collectionView === "milestones"
                            ? {
                                model: t(
                                  "模型发布",
                                  "Model release",
                                  "模型發佈",
                                ),
                                tool: t("工具更新", "Tool update", "工具更新"),
                                embodied: t("具身进展", "Robotics", "具身進展"),
                              }[milestoneType(item)]
                            : item.sourceName}
                        </span>
                        <span>{uiLabel(item.domain)}</span>
                      </div>
                      <button
                        data-signal={item.id}
                        data-more-start={
                          visible.indexOf(item) === limit - firstPageSize
                            ? "true"
                            : undefined
                        }
                        onClick={() => open(item)}
                        aria-controls="radar-reader"
                        aria-label={copy.title}
                      >
                        <strong>{copy.title}</strong>
                        <span className="flow-excerpt">
                          {copy.summary ||
                            t(
                              "来源未提供摘要，可前往 AIHOT 查看详情。",
                              "No excerpt is available. Read the details on AIHOT.",
                              "來源未提供摘要，可前往 AIHOT 查看詳情。",
                            )}
                        </span>
                        <span className="flow-open">
                          {item.feedContentUrl
                            ? t(
                                "站内阅读全文",
                                "Read RSS text here",
                                "站內閱讀全文",
                              )
                            : t("聚焦阅读", "Read in focus", "聚焦閱讀")}{" "}
                          <span aria-hidden="true">↗</span>
                        </span>
                      </button>
                      {collectionView === "milestones" && (
                        <p className="flow-date-note">
                          {item.originalPublication ? (
                            <>
                              {t("原公告", "Announced", "原公告")}{" "}
                              <time dateTime={item.originalPublication.date}>
                                {item.originalPublication.date}
                              </time>
                            </>
                          ) : (
                            t(
                              "原公告日期未核实",
                              "Announcement date unverified",
                              "原公告日期未核實",
                            )
                          )}
                        </p>
                      )}
                      <RadarPractice id={item.id} compact />
                      <div className="flow-card-foot">
                        <span>
                          {reading.saved.includes(item.id)
                            ? t("已收藏", "Saved", "已收藏")
                            : reading.read.includes(item.id)
                              ? t("已读", "Read", "已讀")
                              : !copy.summary
                                ? t("原文可读", "Source available", "原文可讀")
                                : item.summaryKind === "ai-summary"
                                  ? t("AI 摘要", "AI summary", "AI 摘要")
                                  : t("来源摘录", "Source excerpt", "來源摘錄")}
                        </span>
                        <a
                          href={original || item.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          aria-label={`${sourceLabel} · ${copy.title}`}
                        >
                          {sourceLabel} ↗
                        </a>
                      </div>
                    </article>
                  );
                })}
              </div>
            </section>
          ))}
          {!waiting && !filtered.length && (
            <div className="flow-empty">
              <span aria-hidden="true">∅</span>
              <h2>
                {t(
                  "这个频段，暂时没有信号。",
                  "No signals on this frequency.",
                  "這個頻段，暫時沒有訊號。",
                )}
              </h2>
              <p>
                {t(
                  "试试更短的关键词，或清除方向、来源与阅读状态筛选。",
                  "Try a shorter query, or clear the topic, source and reading filters.",
                  "試試更短的關鍵字，或清除方向、來源與閱讀狀態篩選。",
                )}
              </p>
              <button onClick={() => update(defaults)}>
                {t("清除筛选", "Clear filters", "清除篩選")} →
              </button>
            </div>
          )}
        </section>
        {status === "error" ? (
          <button className="flow-more" onClick={retry}>
            {t("重新加载档案", "Retry archive", "重新載入檔案")} ↻
          </button>
        ) : (
          (!waiting || visible.length > 0) &&
          more && (
            <button
              className="flow-more"
              disabled={status === "loading"}
              onClick={() => {
                pendingMore.current = true;
                setLimit((n) => n + firstPageSize);
              }}
            >
              {status === "loading"
                ? t("正在加载…", "Loading…", "正在載入…")
                : t(
                    "沿时间线继续",
                    "Continue along the timeline",
                    "沿時間線繼續",
                  )}{" "}
              ↓
            </button>
          )
        )}
      </div>
      <section
        hidden={!readerOpen}
        id="radar-reader"
        ref={reader}
        tabIndex={-1}
        className="flow-focus"
        aria-label={t("聚焦阅读", "Focus reader", "聚焦閱讀")}
        onKeyDown={(e) => {
          if (
            e.target.closest(
              "input,select,textarea,[contenteditable='true']",
            ) ||
            e.altKey ||
            e.ctrlKey ||
            e.metaKey
          )
            return;
          if (e.key === "Escape") {
            e.preventDefault();
            closeReader();
          } else if (e.key.toLowerCase() === "j") {
            e.preventDefault();
            move(1);
          } else if (e.key.toLowerCase() === "k") {
            e.preventDefault();
            move(-1);
          }
        }}
      >
        <div className="flow-focusbar">
          <button onClick={closeReader}>
            ← {t("返回信号流", "Back to the feed", "返回訊號流")}
          </button>
          <span>
            {t("聚焦", "FOCUS", "聚焦")} /{" "}
            {selectedIndex < 0
              ? "—"
              : String(selectedIndex + 1).padStart(2, "0")}
          </span>
          <nav aria-label={t("快速巡航", "Quick navigation", "快速巡航")}>
            <button
              aria-label={t("上一条资讯", "Previous signal", "上一條資訊")}
              disabled={!adjacentSignal(filtered, selectedId, -1) || waiting}
              onClick={() => move(-1)}
            >
              ←
            </button>
            <button
              aria-label={t("下一条资讯", "Next signal", "下一條資訊")}
              disabled={!adjacentSignal(filtered, selectedId, 1) || waiting}
              onClick={() => move(1)}
            >
              →
            </button>
          </nav>
        </div>
        {outsideResults && !waiting && (
          <p className="flow-notice" role="status">
            {t(
              "这条已离开当前筛选结果，你仍可继续阅读或查看下一条。",
              "This signal is outside the current results. Keep reading or continue to the next one.",
              "此訊號已離開目前篩選結果，仍可繼續閱讀或查看下一條。",
            )}
          </p>
        )}
        {waiting && !selected ? (
          <p className="flow-notice" role="status">
            {t(
              status === "error"
                ? "暂时无法读取档案，请重试。"
                : "正在读取档案…",
              status === "error"
                ? "The archive is unavailable. Please retry."
                : "Loading the archive…",
              status === "error"
                ? "暫時無法讀取檔案，請重試。"
                : "正在讀取檔案…",
            )}
          </p>
        ) : selected ? (
          <RadarItem
            key={selected.id}
            item={selected}
            contextFirst
            headingAs="h2"
            showFullContent
          />
        ) : (
          <div className="flow-empty">
            <h2>
              {t(
                "这条信号没有找到。",
                "This signal was not found.",
                "找不到此訊號。",
              )}
            </h2>
            <button onClick={closeReader}>
              {t("返回信号流", "Back to the feed", "返回訊號流")} →
            </button>
          </div>
        )}
        {status === "error" && (
          <button className="flow-more" onClick={retry}>
            {t("重新加载档案", "Retry archive", "重新載入檔案")} ↻
          </button>
        )}
        <nav
          className="flow-next"
          aria-label={t("巡航控制", "Cruise controls", "巡航控制")}
        >
          <button
            disabled={!adjacentSignal(filtered, selectedId, -1) || waiting}
            onClick={() => move(-1)}
          >
            ← {t("上一条", "Previous", "上一條")} <kbd>K</kbd>
          </button>
          <span>
            {t(
              "不自动标记已读",
              "You decide when it is read",
              "不自動標記已讀",
            )}
          </span>
          <button
            disabled={!adjacentSignal(filtered, selectedId, 1) || waiting}
            onClick={() => move(1)}
          >
            {t("下一条", "Next", "下一條")} → <kbd>J</kbd>
          </button>
        </nav>
        <p className="flow-keyboard">
          {t(
            "J / K 切换 · Esc 返回",
            "J / K to navigate · Esc to return",
            "J / K 切換 · Esc 返回",
          )}
        </p>
      </section>
      {reading.error && (
        <p className="flow-notice" role="status">
          {t(
            "浏览器存储不可用，本次阅读状态仅在当前访问有效。",
            "Browser storage is unavailable. Reading state lasts for this visit only.",
            "瀏覽器儲存不可用，閱讀狀態僅於本次造訪有效。",
          )}
        </p>
      )}
    </main>
  );
}
