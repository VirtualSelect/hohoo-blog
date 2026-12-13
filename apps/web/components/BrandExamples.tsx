"use client";

import { useState } from "react";
import { searchTerms } from "../lib/section-search.mjs";
import { profileWorks } from "../lib/profile";
import Link from "../runtime/Link";
import { useText } from "./Shell";
import s from "./BrandTrace.module.css";

function Article({ kind }: { kind: "stream" | "search" }) {
  const t = useText();
  const work = profileWorks.find((w) => w.kind === kind)!;
  return (
    <div className={s.links}>
      <Link to={"/docs/" + work.articleId.slice(4)}>
        {t("读完整记录", "Read the study", "讀完整紀錄")} →
      </Link>
    </div>
  );
}

export function StreamExample() {
  const t = useText();
  const [choice, select] = useState(0);
  const examples = [
    {
      label: t("缺少终止标记", "Missing [DONE]", "缺少終止標記"),
      preview: "你好，",
      result: "INCOMPLETE_STREAM",
    },
    {
      label: t("长度受限", "Length limit", "長度受限"),
      preview: "你好，Java 🌱",
      result: "INCOMPLETE_FINISH",
    },
    {
      label: t("完整结束", "Complete", "完整結束"),
      preview: "你好，Java 🌱",
      result: "stop + [DONE]",
    },
  ];
  const record = examples[choice];
  const accepted = choice === 2;
  const title = t(
    "哪一次能写入历史？",
    "Which reply makes it into history?",
    "哪一次能寫入歷史？",
  );
  return (
    <section className={s.trace} aria-label={title}>
      <div className={s.copy}>
        <span className={s.tag}>JAVA　/　SSE</span>
        <h3>{title}</h3>
        <p>
          {t(
            "把结局从「长度受限」换成「完整结束」。屏幕上的字一模一样，但只有后一种情况会把提问和回答一起写进历史。",
            "Compare the length limit with a complete response. The preview looks identical. Only a complete response commits the question and reply together.",
            "把結局從「長度受限」換成「完整結束」。畫面上的字完全一樣，但只有後者會把提問和回答一起寫入歷史。",
          )}
        </p>
        <p className={s.scope}>
          {t(
            "选自 22 个本机 HTTP 测试案例。这里回看固定记录，不调用模型。",
            "Three of 22 local HTTP tests. These are recorded cases with no model call.",
            "選自 22 個本機 HTTP 測試案例。這裡回看固定紀錄，不呼叫模型。",
          )}
        </p>
        <Article kind="stream" />
      </div>
      <div className={s.figure}>
        <div
          className={s.switch}
          role="group"
          aria-label={t("结束方式", "Stream ending", "結束方式")}
        >
          {examples.map(({ label }, i) => (
            <button
              key={i}
              type="button"
              aria-pressed={choice === i}
              onClick={() => select(i)}
            >
              {label}
            </button>
          ))}
        </div>
        <dl className={s.records} aria-live="polite" aria-atomic="true">
          <div>
            <dt>{t("屏幕预览", "Preview", "畫面預覽")}</dt>
            <dd>{record.preview}</dd>
          </div>
          <div>
            <dt>{t("协议结果", "Protocol", "協定結果")}</dt>
            <dd>{record.result}</dd>
          </div>
          <div>
            <dt>{t("历史消息数", "Messages", "歷史訊息數")}</dt>
            <dd>
              2 → {accepted ? 4 : 2}　
              {accepted
                ? t("已写入", "Committed", "已寫入")
                : t("保持原样", "Unchanged", "保持原樣")}
            </dd>
          </div>
        </dl>
      </div>
    </section>
  );
}

// Use the same tokenizer as full-text search and keep the source Chinese in all locales.
const phrases = ["保证成功", "验证成功"].map((text) => ({
  text,
  terms: searchTerms(text),
}));
export function SearchExample() {
  const t = useText();
  const [selected, select] = useState(1);
  const term = phrases[0].terms[selected];
  const explanations = [
    t(
      "「保证」只出现在提问里。原文没有承诺缓存能保证成功。",
      "Only the question says “guarantee”. The passage makes no such promise about caching.",
      "「保证」只出現在提問裡。原文沒有承諾快取能保證成功。",
    ),
    t(
      "「证成」横跨两个词。两边都能切出这两个字，含义却不同。",
      "The pair 证成 crosses a word boundary. It occurs twice without conveying the same claim.",
      "「证成」橫跨兩個詞。兩邊都能切出這兩個字，含義卻不同。",
    ),
    t(
      "两边都有「成功」。原文说的是响应通过验证后才提交，不能据此推断缓存效果。",
      "Both contain “success”. The passage is about committing a validated response, not the effect of caching.",
      "兩邊都有「成功」。原文說的是回應通過驗證後才提交，無法據此推斷快取效果。",
    ),
  ];
  const title = t(
    "检索到底匹配了什么？",
    "What did search actually match?",
    "檢索到底比對到什麼？",
  );
  return (
    <section className={s.trace} aria-label={title}>
      <div className={s.copy}>
        <span className={s.tag}>SEARCH　/　V1</span>
        <h3>{title}</h3>
        <p>
          {t(
            "搜索「缓存 保证成功」时，一篇会话并发文章进入了前五。试着选择一组相邻的字，看看它在两个短语里分别出现在哪里。",
            "A search for “缓存 保证成功” (cache guarantees success) ranked an article on concurrent sessions in the top five. Select a character pair to locate it in each phrase.",
            "搜尋「缓存 保证成功」時，一篇工作階段並行文章進入前五。選一組相鄰的字，看看它在兩個短語裡分別出現在哪裡。",
          )}
        </p>
        <p className={s.scope}>
          {t(
            "取自 v1 中文检索记录。下方对比沿用原始简中词组。",
            "From the v1 Chinese search evaluation. The phrases retain their original simplified Chinese.",
            "取自 v1 中文檢索紀錄。比對時保留原始簡中詞組。",
          )}
        </p>
        <Article kind="search" />
      </div>
      <div className={s.figure}>
        <div
          className={s.switch}
          role="group"
          aria-label={t(
            "选择相邻双字",
            "Choose a character pair",
            "選擇相鄰雙字",
          )}
        >
          {phrases[0].terms.map((value: string, i: number) => (
            <button
              type="button"
              lang="zh-CN"
              key={value}
              aria-pressed={selected === i}
              onClick={() => select(i)}
            >
              {value}
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true">
          <dl className={s.records}>
            {phrases.map(({ text }, i) => {
              const offset = text.indexOf(term);
              return (
                <div key={text}>
                  <dt>
                    {i
                      ? t("原文用词", "Passage", "原文用詞")
                      : t("查询用词", "Query", "查詢用詞")}
                  </dt>
                  <dd lang="zh-CN">
                    {offset < 0 ? (
                      text
                    ) : (
                      <>
                        {text.slice(0, offset)}
                        <mark>{term}</mark>
                        {text.slice(offset + term.length)}
                      </>
                    )}
                  </dd>
                </div>
              );
            })}
          </dl>
          <p className={s.explanation}>{explanations[selected]}</p>
        </div>
      </div>
    </section>
  );
}
