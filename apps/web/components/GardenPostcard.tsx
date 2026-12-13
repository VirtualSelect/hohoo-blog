"use client";
import type { ContentEntry } from "../lib/site-types";
import Link from "../runtime/Link";
import { useText } from "./Shell";
import s from "./GardenPostcard.module.css";

export default function GardenPostcard({ letter }: { letter: ContentEntry }) {
  const t = useText();
  const original = letter.translationStatus === "MISSING";
  return (
    <section className={s.desk} aria-labelledby="postcard-heading">
      <div className={s.inner}>
        <header className={s.heading}>
          <h2 id="postcard-heading">
            {t("花园来信", "A letter from the garden", "花園來信")}
          </h2>
          <Link to="/about?experience=secret">
            {t("打开主题彩蛋", "Open the theme surprise", "打開主題彩蛋")} ↗
          </Link>
        </header>
        <div className={s.postcard}>
          <div className={s.image}>
            <img
              src="/media/design/garden-scene.webp"
              alt={t(
                "花园里，一只猫趴在书上睡着了。",
                "A cat asleep on a stack of books in the garden.",
                "花園裡，一隻貓趴在書上睡著了。",
              )}
              loading="lazy"
              decoding="async"
              width="1853"
              height="849"
            />
            <span aria-hidden="true">✦　HOHOO’S AI LAB</span>
          </div>
          <div className={s.note}>
            <div className={s.postline}>
              POSTCARD　/　01
              <div className={s.postage} aria-hidden="true">
                <div className={s.stamp}>
                  <img
                    src="/brand/hohoo-startrail-mark.svg"
                    alt=""
                    width="41"
                    height="41"
                    loading="lazy"
                  />
                  HOHOO
                </div>
                <svg viewBox="0 0 145 90">
                  <g fill="none" stroke="currentColor" strokeWidth="1.3">
                    <circle r="38" cx="42" cy="46" />
                    <circle r="34" cx="42" cy="46" />
                    <path
                      id="post-curve"
                      d="M15 45a27 27 0 0 1 54 0"
                      stroke="none"
                    />
                    <path d="M9 38H75M9 54H75M72 32c22 -20 43 11 69 -5 M76 40c22 -20 43 11 69 -5M78 48c22 -20 43 11 69 -5M77 56c22 -20 43 11 69 -5" />
                  </g>
                  <g
                    fill="currentColor"
                    fontFamily="Georgia,serif"
                    fontSize="11"
                  >
                    <text x="42" y="50" textAnchor="middle">
                      {letter.date?.replaceAll("-", ".")}
                    </text>
                    <text letterSpacing="2">
                      <textPath
                        href="#post-curve"
                        startOffset="50%"
                        textAnchor="middle"
                      >
                        HOHOO
                      </textPath>
                    </text>
                    <text x="42" y="69" textAnchor="middle">
                      ✦
                    </text>
                  </g>
                </svg>
              </div>
            </div>
            <h3>
              {t(
                "你好，我是 Hohoo。",
                "Hello, I’m Hohoo.",
                "你好，我是 Hohoo。",
              )}
            </h3>
            <p>
              {t(
                "很久以前，我搭好了第一个博客，却没写下去。现在，我一边学 AI，一边在这里记下实验里的发现和疑问。",
                "Years ago, I started a blog and let it go quiet. Now I use it to share what my AI experiments teach me and the questions they leave open.",
                "很久以前，我架好了第一個部落格，卻沒寫下去。現在，我一邊學 AI，一邊在這裡記下實驗中的發現和疑問。",
              )}
            </p>
            <p>
              {t(
                "重新开始时，我给自己留了一句话。",
                "When I started again, I left myself a note.",
                "重新開始時，我給自己留了一句話。",
              )}
            </p>
            <strong>
              {t(
                "永远不要缺少重新开始的勇气。",
                "Never lose the courage to start again.",
                "永遠不要缺少重新開始的勇氣。",
              )}
            </strong>
            <div className={s.signed}>
              {original ? (
                <a
                  href={letter.href.replace(/^\/(en|zh-TW)\//, "/")}
                  hrefLang="zh-CN"
                >
                  {t("读简体原文", "Read in Chinese", "讀簡體中文原文")} ↗
                </a>
              ) : (
                <Link to={letter.href}>
                  {t(
                    `读《${letter.title}》`,
                    `Read “${letter.title}”`,
                    `讀《${letter.title}》`,
                  )}{" "}
                  ↗
                </Link>
              )}
              <span aria-hidden="true">Hohoo</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
