import { uiLabel } from "@site/src/utils/ui-labels";
import { translate } from "@lab/runtime/Translate";
import React from "react";
import Link from "@lab/runtime/Link";
import { useContentData } from "@lab/runtime/data";
import useSiteConfig from "@lab/runtime/context";
import WritingKind from "./WritingKind";
import { Status } from "@lab/components/ContentStatus";
export { Status };
export function useContent() {
  return useContentData("content-index");
}
export function useEnglish() {
  return useSiteConfig().i18n.currentLocale === "en";
}
export function Section({ label, title, to, children }) {
  return (
    <section className="hh-section">
      <div className="hh-section-heading">
        <div>
          {label && <p className="hh-eyebrow">{uiLabel(label)}</p>}
          <h2>{title}</h2>
        </div>
        {to && (
          <Link to={to} aria-label={title}>
            →
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}
export function ContentRows({
  items,
  empty = translate({
    id: "ui.2935251044",
    message: "\u6682\u65E0\u5DF2\u53D1\u5E03\u5185\u5BB9\u3002",
  }),
}) {
  const en = useEnglish();
  return items.length ? (
    <ol className="hh-rows">
      {items.map((item) => (
        <li key={item.id}>
          <div>
            <span className="hh-eyebrow">
              {item.type === "doc" ? (
                <WritingKind entry={item} />
              ) : (
                uiLabel(item.type)
              )}{" "}
              {item.number && "/ " + item.number}
            </span>
            <h3>
              <Link to={item.href}>
                {en ? item.titleEn || item.title : item.title}
              </Link>
            </h3>
            {(item.description || item.descriptionEn) && (
              <p>
                {en ? item.descriptionEn || item.description : item.description}
              </p>
            )}
          </div>
          <div className="hh-row-meta">
            {item.date && <time dateTime={item.date}>{item.date}</time>}
            {item.minutes && (
              <span>
                {item.minutes} {uiLabel("MIN")}
              </span>
            )}
            <Status value={item.status} />
          </div>
        </li>
      ))}
    </ol>
  ) : (
    <p className="hh-empty">{en ? "No published entries yet." : empty}</p>
  );
}
export function Related({ ids = [], title }) {
  const { entries } = useContent();
  const en = useEnglish();
  const items = ids
    .map((id) => entries.find((e) => e.id === id))
    .filter(Boolean);
  return items.length ? (
    <Section
      title={
        title ||
        (en
          ? "Related content"
          : translate({
              id: "ui.47206b4f17",
              message: "\u7EE7\u7EED\u63A2\u7D22",
            }))
      }
    >
      <ContentRows items={items} />
    </Section>
  ) : null;
}
