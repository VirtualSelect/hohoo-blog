"use client";

import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ComponentType,
} from "react";
import { useRouter } from "next/navigation";
import { Status } from "@site/src/components/ContentUI";
import { blogFragmentTarget } from "../lib/navigation";
import { postcardId, profileWorks } from "../lib/profile";
import { useSite } from "../runtime/context";
import Link from "../runtime/Link";
import BrandSculpture from "./BrandSculpture";
import GardenPostcard from "./GardenPostcard";
import { useText } from "./Shell";
import styles from "./ProfilePage.module.css";

function ReturnToReading() {
  const t = useText();
  const { locale } = useSite();
  const router = useRouter();
  const [canReturn, setCanReturn] = useState(false);
  useEffect(() => {
    const sync = () => {
      const target = blogFragmentTarget(locale, location.hash, location.search);
      if (target) {
        router.replace(target);
        return;
      }
      const nav = window.navigation;
      const index = nav?.currentEntry?.index ?? -1;
      const previous = index > 0 ? nav?.entries()[index - 1] : null;
      setCanReturn(
        Boolean(
          previous?.sameDocument &&
            previous.url &&
            new URL(previous.url).pathname !== location.pathname,
        ),
      );
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, [locale, router]);
  if (!canReturn) return null;
  return (
    <button type="button" className={styles.back} onClick={() => router.back()}>
      ← {t("返回上页", "Go back", "返回上頁")}
    </button>
  );
}

function WorkDrawing({
  kind,
}: {
  kind: (typeof profileWorks)[number]["kind"];
}) {
  return (
    <svg
      className={styles.drawing}
      viewBox="0 0 74 64"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.4"
      strokeLinejoin="round"
    >
      {kind === "stream" ? (
        <>
          <path d="M4 8h49v29H26L15 47V37H4Z M12 16h31M12 23h20M36 23h8M12 30h15" />
          <path d="M35 42v7h19l11 8v-8h5V21H57" strokeDasharray="3 2" />
          <path d="M39 42h25" strokeWidth="3" />
        </>
      ) : kind === "motion" ? (
        <>
          <ellipse cx="36" cy="44" rx="31" ry="11" />
          <ellipse cx="36" cy="44" rx="17" ry="6" />
          <path d="m36 5 17 9v18l-17 9-17-9V14ZM19 14l17 10 17-10M36 24v17" />
          <path strokeDasharray="2 3" d="M36 5v16M6 23h8m44 0h8" />
        </>
      ) : (
        <>
          <path d="M8 8h43v34H8Z M8 16h43M13 12h2m3 0h2m3 0h2M14 23h24M14 29h14M14 35h17" />
          <circle cx="48" cy="38" r="12" />
          <path strokeWidth="3" d="M56 47l10 10" />
          <path d="M14 47v4h28" />
        </>
      )}
    </svg>
  );
}

function SelectedWorks() {
  const t = useText();
  const { globalData } = useSite();
  const entries = globalData["content-index"].entries;
  const [Trace, setTrace] = useState<ComponentType | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [failed, setFailed] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => {
    if (!expanded || !panel.current) return;
    panel.current.focus({ preventScroll: true });
    panel.current.scrollIntoView({ block: "start", behavior: "instant" });
  }, [expanded]);

  async function toggle() {
    if (expanded) {
      setExpanded(false);
      trigger.current?.focus();
      return;
    }
    setExpanded(true);
    setFailed(false);
    if (!Trace) {
      try {
        const { default: Component } = await import("./BrandTrace");
        setTrace(() => Component);
      } catch {
        setFailed(true);
      }
    }
  }
  return (
    <section
      id="selected-work"
      aria-labelledby="work-title"
      className={styles.wrap}
    >
      <header className={styles.sectionTitle}>
        <h2 id="work-title">{t("代表作品", "Selected work", "代表作品")}</h2>
        <span className={styles.label} aria-hidden="true">
          {t("SELECTED WORK", "01 — 03")}
        </span>
        <Link to="/projects">
          {t("全部项目", "All projects", "全部專案")} ↗
        </Link>
      </header>
      <div className={styles.works}>
        {profileWorks.map(
          ({ projectId, articleId, kind, question, label }, index) => {
            const project = entries.find((e) => e.id === projectId);
            const article = entries.find((e) => e.id === articleId);
            if (!project || project.status === "archived") return null;
            return (
              <article key={projectId}>
                <div className={styles.category}>
                  <span className={styles.label}>
                    0{index + 1}　/　{label}
                  </span>
                  <WorkDrawing kind={kind} />
                </div>
                <h3>
                  <Link to={project.href}>
                    {project.title}&nbsp;<span aria-hidden="true">↗</span>
                  </Link>
                </h3>
                <Status value={project.status} />
                {article && (
                  <Link className={styles.question} to={article.href}>
                    {t(question[0], question[1], question[2])}&nbsp;
                    <span aria-hidden="true">→</span>
                  </Link>
                )}
                {kind === "motion" && (
                  <button
                    className={styles.disclose}
                    ref={trigger}
                    type="button"
                    aria-controls="profile-trace"
                    aria-expanded={expanded}
                    onClick={toggle}
                  >
                    <span aria-hidden="true">{expanded ? "−" : "+"}</span>
                    {expanded
                      ? t("收起轨迹", "Hide traces", "收起軌跡")
                      : t(
                          "对比种子 2017 的两条轨迹",
                          "Compare traces for seed 2017",
                          "比較種子 2017 的兩條軌跡",
                        )}
                  </button>
                )}
              </article>
            );
          },
        )}
      </div>
      <div
        className={styles.panel}
        id="profile-trace"
        ref={panel}
        tabIndex={-1}
        hidden={!expanded}
      >
        {expanded &&
          (Trace ? (
            <Trace />
          ) : (
            <p role="status">
              {failed
                ? t(
                    "轨迹加载失败，请收起后重试。",
                    "Could not load the traces. Close and reopen to retry.",
                    "軌跡載入失敗，請收起後重試。",
                  )
                : t(
                    "正在读取实验轨迹…",
                    "Loading the experiment traces…",
                    "正在讀取實驗軌跡…",
                  )}
            </p>
          ))}
        <button className={styles.disclose} type="button" onClick={toggle}>
          ↑ {t("收起并回到作品", "Close and return to work", "收起並回到作品")}
        </button>
      </div>
    </section>
  );
}

export default function ProfilePage() {
  const t = useText();
  const { globalData } = useSite();
  const letter = globalData["content-index"].entries.find(
    (e) => e.id === postcardId,
  );
  return (
    <main className={styles.profile}>
      <div className={styles.wrap}>
        <div className={styles.hero}>
          <div className={styles.intro}>
            <div className={styles.eyebrow}>
              <span aria-hidden="true">✦</span> JAVA DEVELOPER　/　AI EXPLORER
            </div>
            <h1>
              Hohoo<span>.</span>
            </h1>
            <p className={styles.motto}>
              {t(
                "写 Java，也写下没跑通的事。",
                "I write Java. I write about what fails, too.",
                "寫 Java，也記下沒跑通的事。",
              )}
            </p>
            <p className={styles.bio}>
              {t(
                "半句回答该不该存？停稳的滑块为何又动了？",
                "Save a partial reply? Why did a stopped slider move again?",
                "半句回答該不該存？停穩的滑塊為何又動了？",
              )}{" "}
              <span>
                {t(
                  "我把问题做成能重跑的实验，也留下失败的样本。",
                  "I make experiments you can rerun, failures included.",
                  "我把問題做成能重跑的實驗，也留下失敗的樣本。",
                )}
              </span>
            </p>
            <div className={styles.actions}>
              <Link className={styles.primary} to="/explore">
                {t("进入博客", "Enter blog", "進入部落格")}
                <span aria-hidden="true">→</span>
              </Link>
              <Link to="#selected-work" replace>
                {t("看代表作", "See my work", "看代表作")}{" "}
                <span aria-hidden="true">↓</span>
              </Link>
              <a
                href="https://github.com/VirtualSelect"
                target="_blank"
                rel="noopener noreferrer"
              >
                <svg
                  viewBox="0 0 24 24"
                  width="19"
                  height="19"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <path d="M12 .7C5.65.7.5 5.9.5 12.3c0 5.1 3.3 9.5 7.9 11 .6.1.8-.3.8-.6v-2c-3.2.7-3.9-1.4-3.9-1.4-.5-1.4-1.3-1.7-1.3-1.7-1.1-.7 0-.7 0-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.6 1.3 3.4 1a2.5 2.5 0 0 1 .7-1.5C7.4 17.3 4.6 16.2 4.6 12a4.5 4.5 0 0 1 1.2-3.2 4.1 4.1 0 0 1 .1-3.2s1-.3 3.3 1.2a11.6 11.6 0 0 1 5.9 0C17.4 5.3 18.4 5.6 18.4 5.6a4 4 0 0 1 .1 3.2 4.6 4.6 0 0 1 1.2 3.2c0 4.2-2.8 5.3-5.5 5.6.4.4.8 1.1.8 2.2v2.9c0 .4.2.7.8.6a11.6 11.6 0 0 0 7.8-11C23.6 5.9 18.4.7 12 .7Z" />
                </svg>
                GitHub ↗
              </a>
            </div>
          </div>
          <BrandSculpture />
          <ReturnToReading />
        </div>
      </div>
      <SelectedWorks />
      {letter && <GardenPostcard letter={letter} />}
    </main>
  );
}
