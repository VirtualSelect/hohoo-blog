import { profileWorks } from "../lib/profile";
import { useSite } from "../runtime/context";
import Link from "../runtime/Link";
import { useText } from "./Shell";
import styles from "./ProjectReading.module.css";

export default function ProjectReading({ projectId }: { projectId: string }) {
  const { globalData } = useSite();
  const t = useText();
  const work = profileWorks.find((item) => item.projectId === projectId);
  if (!work) return null;
  const { question } = work;
  const entries = globalData["content-index"].entries;
  const article = entries.find((entry) => entry.id === work.articleId);
  if (
    !article ||
    article.status !== "published" ||
    article.translationStatus === "MISSING"
  )
    return null;

  const lab = entries.find(
    (entry) =>
      entry.type === "lab" &&
      article.related?.includes(entry.id) &&
      entry.translationStatus !== "MISSING",
  );
  const braking = entries.find(
    (entry) =>
      entry.id === "doc:embodied-ai/mujoco-dropout-braking" &&
      article.prerequisites?.includes(entry.id) &&
      entry.translationStatus !== "MISSING",
  );
  return (
    <section className={styles.reading} aria-labelledby="project-reading">
      <div>
        <span className="hh-eyebrow">
          {t("精选研读", "Featured reading", "精選閱讀")}
          {article.date && (
            <>
              {" · "}
              <time dateTime={article.date}>{article.date}</time>
            </>
          )}
        </span>
        <h2 id="project-reading">
          <Link to={article.href}>
            {t(question[0], question[1], question[2])}{" "}
            <span aria-hidden="true">→</span>
          </Link>
        </h2>
      </div>
      {(lab || work.kind === "motion") && (
        <div className={styles.links}>
          {braking && (
            <Link to={braking.href}>
              {t("失联制动前篇", "Dropout braking", "失聯制動前篇")}
            </Link>
          )}
          {lab && (
            <Link to={lab.href}>{t("实验档案", "Lab record", "實驗檔案")}</Link>
          )}
          {work.kind === "motion" && (
            <Link to={article.href + "#reproduce"}>
              {t("复现实验", "Reproduce", "重現實驗")}
            </Link>
          )}
        </div>
      )}
    </section>
  );
}
