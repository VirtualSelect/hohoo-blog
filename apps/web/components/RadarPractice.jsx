"use client";
import registry from "@site/data/radar-practice.json";
import { useSite } from "../runtime/context";
import { useText } from "./Shell";

export const practiceIds = new Set(registry.map((entry) => entry.signalId));

export default function RadarPractice({
  id,
  expanded = false,
  compact = false,
}) {
  const t = useText(),
    { locale } = useSite(),
    item = registry.find((r) => r.signalId === id);
  if (!item) return null;
  const language = locale === "en" ? 1 : locale === "zh-TW" ? 2 : 0;
  const href = (locale === "zh-CN" ? "" : "/" + locale) + item.href;
  if (compact)
    return (
      <a className="flow-practice-link" href={href}>
        <span>{t("本站实践", "In practice", "本站實踐")}</span>
        {item.label[language]} →
      </a>
    );
  return (
    <details open={expanded}>
      <summary>
        {t("从资讯到验证", "From signal to investigation", "從資訊到驗證")}
      </summary>
      <p>{item.question[language]}</p>
      <p>
        <a className="radar-practice-link" href={href}>
          {item.label[language]} →
        </a>
      </p>
      <p className="hh-meta">
        {t(
          "阅读问题仅用于对照。实验范围与限制见站内原文。",
          "Use this question for comparison. See the linked article for the scope and limits of the work.",
          "閱讀問題僅供對照。實驗範圍與限制見站內原文。",
        )}
      </p>
    </details>
  );
}
