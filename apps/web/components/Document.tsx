"use client";
import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useDoc } from "../runtime/doc";
import { useSite } from "../runtime/context";
import { profileWorks } from "../lib/profile";
import profileLinks from "./ProfileLinks.module.css";
import type { PropsWithChildren } from "react";
import type { ReaderWidth } from "../lib/reader-settings.ts";
import { useText } from "./Shell";
import Link from "../runtime/Link";
import DocReadingContext from "@site/src/components/DocReadingContext";
import ReproductionGuide from "./ReproductionGuide";
import CodeCopyDialog from "./CodeCopyDialog";
import TranslationNotice from "@site/src/components/TranslationNotice";
import ArticleContents from "./ArticleContents";
import ArticleBrief from "./ArticleBrief";
const ConversationWorkbench = dynamic(() => import("./ConversationWorkbench"));
import ReadingReflection from "./ReadingReflection";
const RequestJourney = dynamic(() => import("./RequestJourney"));
import TryIt from "./TryIt";
const ErrorClinic = dynamic(() => import("./ErrorClinic"));
const PracticeCompanion = dynamic(() => import("./PracticeCompanion"));
import ArticleHistory from "./ArticleHistory";
import VisitorStats from "./VisitorStats";
const FlagshipExperience = dynamic(() => import("./FlagshipExperience"));
const MujocoEvidence = dynamic(() => import("./MujocoEvidence"));
const OutputValidation = dynamic(() => import("./OutputValidation"));
import {
  readerSettingsKey,
  parseReaderSettings,
} from "../lib/reader-settings.ts";
export default function Document({ children }: PropsWithChildren) {
  const d = useDoc(),
    t = useText(),
    ref = useRef<HTMLDivElement>(null);
  const { globalData } = useSite();
  const featuredWork =
    d.kind === "docs" &&
    profileWorks.find((work) => work.articleId === "doc:" + d.metadata.id);
  const project =
    featuredWork &&
    globalData["content-index"].entries.find(
      (entry) =>
        entry.id === featuredWork.projectId && entry.status !== "archived",
    );
  const [readerWidth, setReaderWidth] = useState<ReaderWidth>("standard");
  const [storageError, setStorageError] = useState(false);
  const [manualCode, setManualCode] = useState<{
    text: string;
    source: string;
  } | null>(null);
  const manualCopyTrigger = useRef<HTMLButtonElement>(null);
  const imageDialog = useRef<HTMLDialogElement>(null);
  const imageTrigger = useRef<HTMLButtonElement>(null);
  const [figureActualSize, setFigureActualSize] = useState(false);
  const [zoomImage, setZoomImage] = useState<{
    src: string;
    alt: string;
  } | null>(null);
  useEffect(() => {
    try {
      setReaderWidth(
        parseReaderSettings(localStorage.getItem(readerSettingsKey)).width,
      );
    } catch {}
  }, []);
  function toggleWidth() {
    const width = readerWidth === "wide" ? "standard" : "wide";
    setReaderWidth(width);
    try {
      localStorage.setItem(
        readerSettingsKey,
        JSON.stringify({ version: 1, width }),
      );
      setStorageError(false);
    } catch {
      setStorageError(true);
    }
  }
  useEffect(() => {
    setManualCode(null);
    manualCopyTrigger.current = null;
    const buttons: HTMLButtonElement[] = [];
    const cleanups: (() => void)[] = [];
    const timers = new Set<ReturnType<typeof setTimeout>>();
    for (const pre of ref.current?.querySelectorAll("pre") || []) {
      const b = window.document.createElement("button");
      b.className = "copy-code";
      b.type = "button";
      b.setAttribute("aria-live", "polite");
      b.textContent = t("复制", "Copy", "複製");
      b.onclick = async () => {
        if (b.getAttribute("aria-disabled") === "true") return;
        // Keep keyboard focus while feedback is announced. A native disabled
        // button drops focus and sends the reader's next Tab back to the page.
        b.setAttribute("aria-disabled", "true");
        const text = pre.querySelector("code")?.textContent || "";
        try {
          await navigator.clipboard.writeText(text);
          b.textContent = t("已复制", "Copied", "已複製");
        } catch {
          if (!b.isConnected) return;
          b.textContent = t("手动复制", "Copy manually", "手動複製");
          manualCopyTrigger.current = b;
          setManualCode({ text, source: d.metadata.permalink });
        }
        if (!b.isConnected) return;
        const timer = setTimeout(() => {
          b.textContent = t("复制", "Copy", "複製");
          b.removeAttribute("aria-disabled");
          timers.delete(timer);
        }, 1800);
        timers.add(timer);
      };
      pre.append(b);
      buttons.push(b);
      if (
        !pre.closest(".reproduction-guide") &&
        (pre.querySelector("code")?.textContent || "").split("\n").length > 12
      ) {
        const expand = window.document.createElement("button");
        expand.type = "button";
        expand.className = "code-expand";
        pre.classList.add("code-collapsed");
        expand.setAttribute("aria-expanded", "false");
        expand.textContent = t(
          "展开完整代码",
          "Show full code",
          "展開完整程式碼",
        );
        expand.onclick = () => {
          const collapsed = pre.classList.toggle("code-collapsed");
          expand.setAttribute("aria-expanded", String(!collapsed));
          expand.textContent = collapsed
            ? t("展开完整代码", "Show full code", "展開完整程式碼")
            : t("收起代码", "Collapse code", "收起程式碼");
        };
        pre.after(expand);
        buttons.push(expand);
        cleanups.push(() => pre.classList.remove("code-collapsed"));
      }
    }
    for (const img of ref.current?.querySelectorAll<HTMLImageElement>(
      ".prose img",
    ) || []) {
      const zoom = window.document.createElement("button");
      zoom.type = "button";
      zoom.className = "image-zoom";
      zoom.textContent = t("放大图片", "Enlarge image", "放大圖片");
      zoom.onclick = () => {
        imageTrigger.current = zoom;
        setFigureActualSize(false);
        setZoomImage({ src: img.currentSrc || img.src, alt: img.alt });
        imageDialog.current?.showModal();
      };
      img.after(zoom);
      buttons.push(zoom);
    }
    return () => {
      timers.forEach(clearTimeout);
      buttons.forEach((b) => b.remove());
      cleanups.forEach((cleanup) => cleanup());
    };
  }, [d, t]);
  return (
    <main
      className="document-layout"
      data-domain={d.frontMatter.domain}
      data-reader-width={readerWidth}
      id="article-top"
    >
      <aside className="document-nav">
        {d.kind === "blog" ? (
          <>
            <Link to="/articles">
              ← {t("全部文章", "All writing", "全部文章")}
            </Link>
            <Link to="/blog">{t("随笔", "Journal", "隨筆")}</Link>
            <Link to="/timeline">
              {t("学习活动", "Learning activity", "學習活動")}
            </Link>
          </>
        ) : (
          <>
            <Link to="/learning">
              ← {t("学习路线", "Learning path", "學習路線")}
            </Link>
            <Link to="/docs/ai-apps">
              {t("AI 应用开发", "AI Applications", "AI 應用開發")}
            </Link>
            <Link to="/docs/llm">LLM</Link>
            <Link to="/docs/rag">
              {t("RAG · 检索增强生成", "RAG", "RAG · 檢索增強生成")}
            </Link>
            <Link to="/docs/embodied-ai">
              {t("具身智能", "Embodied AI", "具身智慧")}
            </Link>
          </>
        )}
      </aside>
      <article className="document-body">
        <header>
          <p className="eyebrow">
            {d.kind === "blog"
              ? t("随笔", "Journal", "隨筆")
              : t("学习 / 实践", "Learn / Practice", "學習 / 實作")}
          </p>
          <h1>{d.metadata.title}</h1>
          {d.kind === "blog" && (
            <div className="journal-cover">
              <span>Hohoo.</span>
              <p>
                {d.metadata.description ||
                  t(
                    "写下经历，也留下思考。",
                    "Experiences and reflections.",
                    "寫下經歷，也留下思考。",
                  )}
              </p>
            </div>
          )}
          <TranslationNotice
            id={(d.kind === "blog" ? "blog:" : "doc:") + d.metadata.id}
            original={"/" + d.route}
          />
          {d.kind === "docs" ? (
            <DocReadingContext position="header" />
          ) : d.kind === "blog" ? (
            <p className="hh-meta">
              {String(d.frontMatter.date).slice(0, 10)} ·{" "}
              <Link to="/hohoo" className={profileLinks.name} rel="author">
                Hohoo
              </Link>
            </p>
          ) : null}
          {d.sourceFallback && (
            <p className="translation-notice">
              {t(
                "当前显示原文。",
                "Showing the original text; this translation is not available.",
                "目前顯示原文，譯文尚未提供。",
              )}
            </p>
          )}
        </header>
        <ArticleBrief route={d.route} headings={d.headings} />
        <ArticleContents headings={d.headings} mobile />
        <nav
          className="mobile-reading-tools"
          aria-label={t("阅读工具", "Reading tools", "閱讀工具")}
        >
          <a
            href="#article-toc"
            onClick={() => {
              const toc = window.document.getElementById("article-toc");
              if (toc instanceof HTMLDetailsElement) toc.open = true;
            }}
          >
            {t("目录", "Contents", "目錄")}
          </a>
          <a href="#article-top">
            {t("回到顶部", "Back to top", "回到頂部")} ↑
          </a>
        </nav>
        <div className="reader-toolbar">
          <button
            type="button"
            aria-pressed={readerWidth === "wide"}
            onClick={toggleWidth}
          >
            {t("宽屏阅读", "Wide reading", "寬螢幕閱讀")}
          </button>
          <a href="#reading-content">
            {t("跳到正文", "Skip to article", "跳至正文")} ↓
          </a>
          {storageError && (
            <small role="status">
              {t(
                "偏好仅本次有效",
                "Preference applies for this visit",
                "偏好僅本次有效",
              )}
            </small>
          )}
        </div>
        {d.route === "docs/ai-apps/java-first-llm" && (
          <FlagshipExperience headings={d.headings} />
        )}
        <div id="reading-content" ref={ref}>
          <ReproductionGuide id={d.metadata.id} />
          {children}
        </div>
        {project && (
          <nav
            className={profileLinks.row}
            aria-label={t("作者与项目", "Author and project", "作者與專案")}
          >
            <Link to="/hohoo">
              Hohoo ·{" "}
              {t(
                "代表作品与联系",
                "Selected work and contact",
                "代表作品與聯絡",
              )}
              <span aria-hidden="true">↗</span>
            </Link>
            <Link to={project.href}>
              {project.title}
              <span aria-hidden="true">→</span>
            </Link>
          </nav>
        )}
        {d.route === "docs/embodied-ai/mujoco-first-pick-place" && (
          <TryIt
            id="mujoco-evidence"
            title={t(
              "真实实验对照",
              "Recorded experiment comparison",
              "真實實驗對照",
            )}
          >
            <MujocoEvidence />
          </TryIt>
        )}
        {d.route === "docs/ai-apps/java-structured-output" && (
          <TryIt
            id="output-validation"
            title={t("输出验收台", "Output validation bench", "輸出驗證台")}
          >
            <OutputValidation />
          </TryIt>
        )}
        {d.route === "docs/ai-apps/java-first-llm" && (
          <details className="manual-extras">
            <summary>
              {t(
                "进阶练习与实践自检",
                "Optional exercises and self-check",
                "進階練習與實作自檢",
              )}
            </summary>
            <TryIt
              id="request-exercise"
              anchors={["request-journey-title"]}
              title={t(
                "请求与错误排查",
                "Requests and troubleshooting",
                "請求與錯誤排查",
              )}
            >
              <RequestJourney />
              <ErrorClinic />
            </TryIt>
            <TryIt
              id="memory-exercise"
              anchors={["conversation-workbench"]}
              title={t("对话记忆", "Conversation memory", "對話記憶")}
            >
              <ConversationWorkbench />
            </TryIt>
            <TryIt
              id="practice-checklist"
              title={t("实践自检", "Practice checklist", "實作自檢")}
            >
              <PracticeCompanion />
            </TryIt>
          </details>
        )}
        <ReadingReflection
          key={d.route}
          route={d.route}
          title={d.metadata.title}
        />
        {d.kind === "docs" && <DocReadingContext position="footer" />}
        <ArticleHistory route={d.route} />
        <VisitorStats variant="article" path={d.route} />
        <div className="article-end">
          <Link to="/articles">
            ← {t("全部文章", "All writing", "全部文章")}
          </Link>
        </div>
      </article>
      <CodeCopyDialog
        text={
          manualCode?.source === d.metadata.permalink ? manualCode.text : null
        }
        onClose={() => {
          setManualCode(null);
          const trigger = manualCopyTrigger.current;
          manualCopyTrigger.current = null;
          if (trigger?.isConnected) trigger.focus({ preventScroll: true });
        }}
      />
      <dialog
        ref={imageDialog}
        className="figure-dialog"
        aria-label={t("图片查看", "Image viewer", "圖片檢視")}
        onClose={() => {
          setZoomImage(null);
          setFigureActualSize(false);
          imageTrigger.current?.focus({ preventScroll: true });
        }}
      >
        <div className="document-figure-toolbar">
          <button onClick={() => imageDialog.current?.close()}>
            {t("关闭", "Close", "關閉")} ×
          </button>
          <button
            aria-pressed={figureActualSize}
            aria-controls="document-figure-scroll"
            onClick={() => setFigureActualSize((value) => !value)}
          >
            {t("原尺寸", "Actual size", "原尺寸")}
          </button>
        </div>
        <p className="document-figure-hint" id="document-figure-help">
          {figureActualSize
            ? t(
                "滑动或用方向键查看图片，Esc关闭。",
                "Scroll or use arrow keys to explore the image. Esc closes it.",
                "滑動或用方向鍵檢視圖片，Esc關閉。",
              )
            : t(
                "图表小字可切换原尺寸查看。",
                "Use actual size to read small chart labels.",
                "圖表小字可切換原尺寸檢視。",
              )}
        </p>
        <div
          key={figureActualSize ? "actual" : "fit"}
          id="document-figure-scroll"
          className="document-figure-scroll"
          data-actual-size={figureActualSize || undefined}
          role="region"
          aria-label={t("图片", "Image", "圖片")}
          aria-describedby="document-figure-help"
          tabIndex={0}
        >
          {zoomImage && <img src={zoomImage.src} alt={zoomImage.alt} />}
        </div>
      </dialog>
      <ArticleContents headings={d.headings} />
    </main>
  );
}
