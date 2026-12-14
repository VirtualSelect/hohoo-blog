"use client";

import { useRef, useState } from "react";
import { domains } from "@site/src/utils/radar.cjs";
import { radarDateTime } from "@site/src/utils/radar-date.mjs";
import { localizedNews } from "@site/src/utils/news-locale.mjs";
import { uiLabel } from "@site/src/utils/ui-labels";
import registry from "@site/data/radar-practice.json";
import { useSite } from "../runtime/context";
import { useText } from "./Shell";
import RadarPractice from "./RadarPractice";
import "./radar-edition.css";

const ordinal = (index) => String(index + 1).padStart(2, "0");

export function RadarMasthead({ latest, search, rss }) {
  const t = useText();
  return (
    <header className="rd-head">
      <div className="rd-date">
        {latest && (
          <time dateTime={latest}>
            {radarDateTime(latest).slice(0, 10).replaceAll("-", ".")}
          </time>
        )}
        <a href="https://aihot.news/" target="_blank" rel="noopener noreferrer">
          {t("外部资讯", "News via", "外部資訊")} · AIHOT ↗
        </a>
      </div>
      <h1>
        AI {t("雷达", "Radar", "雷達")}
        <span className="rd-press">{t("周刊", "Weekly", "週刊")}</span>
        <span className="rd-notes" lang="en">
          Field Notes
        </span>
        <span className="rd-book">{t("月刊", "Monthly", "月刊")}</span>
      </h1>
      <nav aria-label={t("资讯工具", "News tools", "資訊工具")}>
        <button onClick={search}>
          <svg
            aria-hidden="true"
            width="17"
            height="17"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
          >
            <circle cx="10" cy="10" r="7" />
            <path d="m15 15 6 6" />
          </svg>
          {t("查阅档案", "Search archive", "查閱檔案")}
        </button>
        <a href={rss}>RSS ↗</a>
      </nav>
    </header>
  );
}

function Atlas({ domain, filter, practice }) {
  const t = useText();
  return (
    <nav
      className="rd-atlas"
      aria-label={t("按方向查看资讯", "Browse by topic", "按方向查看資訊")}
    >
      {domains.map((key, i) => (
        <button
          key={key}
          data-current={key === domain}
          className="rd-branch"
          onClick={() => filter({ domain: key })}
        >
          <small>{ordinal(i)}</small>
          {uiLabel(key)}
          <span aria-hidden="true">↗</span>
        </button>
      ))}
      <button className="rd-hub" onClick={practice}>
        {t("本站实践", "In practice", "本站實踐")} ↗
      </button>
    </nav>
  );
}

function PracticeTrail({ practice }) {
  const t = useText();
  return (
    <div className="rd-trail">
      <div className="rd-section">
        <h3>{t("沿着线索读", "Follow the thread", "沿著線索讀")}</h3>
        <button onClick={practice}>
          {t("本站实践", "In practice", "本站實踐")} ↗
        </button>
      </div>
      <div>
        {registry.slice(0, 3).map(({ signalId }) => (
          <RadarPractice key={signalId} id={signalId} compact />
        ))}
      </div>
    </div>
  );
}

function Save({ reading, id }) {
  const saved = reading.saved.includes(id);
  const label = saved
    ? ["取消收藏", "Remove bookmark", "取消收藏"]
    : ["收藏资讯", "Save signal", "收藏資訊"];
  const t = useText();
  return (
    <button
      className="rd-save"
      aria-label={t(...label)}
      aria-pressed={saved}
      disabled={!reading.ready}
      onClick={() => reading.toggle("saved", id)}
    >
      <svg
        width="18"
        height="20"
        viewBox="0 0 18 20"
        aria-hidden="true"
        fill={saved ? "currentColor" : "none"}
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinejoin="round"
      >
        <path d="M4 2h10q1.5 0 1.5 1.5V18L9 14l-6.5 4V3.5Q2.5 2 4 2Z" />
      </svg>
    </button>
  );
}

// One set of real headlines for all designs. Keep the reading order and
// selection independent of the archive's URL, pagination and read state.
export default function RadarEdition({ reading, open, filter, practice }) {
  const { items, locale } = useSite();
  const t = useText();
  const [index, setIndex] = useState(0);
  const headline = useRef(null);
  const leads = items.slice(0, 6);
  if (!leads.length) return null;
  const current = leads[index] ? index : 0;
  const lead = leads[current];
  const copy = localizedNews(lead, locale);
  const sourceLanguage = locale !== "zh-CN" && copy.fallback;
  function preview(i, fromList = false) {
    setIndex(i);
    if (!fromList) return;
    // Keep a stacked cover visible when its index is below the fold.
    const button = headline.current;
    if (!button) return;
    const top = button.getBoundingClientRect().top;
    button.focus({ preventScroll: true });
    if (top < 112 || top > innerHeight - 150)
      button.scrollIntoView({ block: "start", behavior: "instant" });
  }
  function shift(delta, fromList = false) {
    preview((current + delta + leads.length) % leads.length, fromList);
  }
  function choose(i) {
    if (i === current || matchMedia("(max-width: 700px)").matches)
      open(leads[i]);
    else preview(i, true);
  }
  function onKeyDown(e) {
    if (e.altKey || e.metaKey || e.ctrlKey || e.shiftKey || e.defaultPrevented)
      return;
    if (
      !headline.current?.getClientRects().length ||
      !e.target.closest(".rd-lead, .rd-row")
    )
      return;
    const key = e.key.toLowerCase(),
      row = e.target.closest(".rd-row");
    if (key === "arrowright" || key === "j") shift(1, !!row);
    else if (key === "arrowleft" || key === "k") shift(-1, !!row);
    else if (key === "s" && reading.ready && !e.repeat)
      reading.toggle("saved", row?.dataset.headline ?? lead.id);
    else return;
    e.preventDefault();
  }
  return (
    <section
      className="rd-edition"
      aria-label={t("近期精选", "Recent highlights", "近期精選")}
      onKeyDown={onKeyDown}
    >
      <div className="rd-shortcuts">
        <button onClick={() => filter({ inbox: "unread" })}>
          {t("未读", "Unread", "未讀")}
        </button>
        <button onClick={() => filter({ inbox: "saved" })}>
          {t("已收藏", "Saved", "已收藏")}
        </button>
        <button onClick={practice}>
          {t("有实践", "In practice", "有實踐")}
        </button>
      </div>
      <div className="rd-spread">
        <Atlas domain={lead.domain} filter={filter} practice={practice} />
        <article
          className="rd-lead"
          data-lead={lead.id}
          data-step={current}
          data-length={copy.title.length > 80 ? "long" : "regular"}
        >
          <div className="rd-picture" aria-hidden="true" />
          <div className="rd-story" aria-live="polite" aria-atomic="true">
            <div className="rd-meta">
              <b>{uiLabel(lead.domain)}</b>
              <span>{lead.sourceName}</span>
              <time dateTime={lead.publishedAt}>
                {radarDateTime(lead.publishedAt).slice(5).replace("-", ".")}
              </time>
            </div>
            <h2 lang={sourceLanguage ? "zh-CN" : undefined}>
              <button ref={headline} onClick={() => open(lead)}>
                {copy.title}
              </button>
            </h2>
            <div className="rd-wave" aria-hidden="true" />
            {copy.summary && (
              <p lang={sourceLanguage ? "zh-CN" : undefined}>{copy.summary}</p>
            )}
            <small>
              {copy.summary &&
                (lead.summaryKind === "ai-summary"
                  ? t("AI 摘要", "AI summary", "AI 摘要")
                  : t("来源摘录", "Source excerpt", "來源摘錄"))}
              {copy.summary && locale !== "zh-CN" && " · "}
              {locale !== "zh-CN" &&
                (copy.fallback
                  ? t("简中原文", "Chinese original", "簡中原文")
                  : t("AI 翻译", "AI translation", "AI 翻譯"))}
            </small>
          </div>
          <div className="rd-actions">
            <button className="rd-open" onClick={() => open(lead)}>
              {t("展开阅读", "Read story", "展開閱讀")}{" "}
              <span aria-hidden="true">↗</span>
            </button>
            <Save reading={reading} id={lead.id} />
            <button
              className="rd-mark"
              disabled={!reading.ready}
              aria-pressed={reading.read.includes(lead.id)}
              onClick={() => reading.toggle("read", lead.id)}
            >
              {reading.read.includes(lead.id)
                ? t("标为未读", "Mark unread", "標為未讀")
                : t("标为已读", "Mark read", "標為已讀")}
            </button>
          </div>
          {leads.length > 1 && (
            <div className="rd-steps">
              <span>
                {ordinal(current)} <span>/ {ordinal(leads.length - 1)}</span>
              </span>
              <div aria-hidden="true">
                {leads.map((r, i) => (
                  <i key={r.id} data-current={current === i} />
                ))}
              </div>
              <button
                aria-label={t("上一条精选", "Previous headline", "上一條精選")}
                onClick={() => shift(-1)}
              >
                ←
              </button>
              <button
                aria-label={t("下一条精选", "Next headline", "下一條精選")}
                onClick={() => shift(1)}
              >
                →
              </button>
            </div>
          )}
        </article>
        {leads.length > 1 && (
          <div className="rd-index">
            <div className="rd-section">
              <h3>{t("本期速览", "At a glance", "本期速覽")}</h3>
              <span>
                {t("按发布时间", "By publication date", "按發佈時間")}
              </span>
            </div>
            {leads.map((item, i) => {
              const row = localizedNews(item, locale);
              return (
                <button
                  key={item.id}
                  className="rd-row"
                  data-headline={item.id}
                  data-domain={item.domain}
                  aria-pressed={current === i}
                  onClick={() => choose(i)}
                  data-read={reading.read.includes(item.id)}
                >
                  <span className="rd-no" aria-hidden="true">
                    {ordinal(i)}
                  </span>
                  <span className="rd-meta">
                    <b>{uiLabel(item.domain)}</b>
                    <time dateTime={item.publishedAt}>
                      {radarDateTime(item.publishedAt)
                        .slice(5, 10)
                        .replace("-", ".")}
                    </time>
                  </span>
                  <strong
                    lang={
                      locale !== "zh-CN" && row.fallback ? "zh-CN" : undefined
                    }
                  >
                    {row.title}
                  </strong>
                  <span className="rd-indicator" aria-hidden="true">
                    ↗
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </div>
      <PracticeTrail practice={practice} />
    </section>
  );
}
