import { notFound, permanentRedirect } from "next/navigation";
import {
  getContent,
  getMessages,
  resolveSegments,
  locales,
  toClientDocument,
} from "../../lib/content";
import Shell from "../../components/Shell";
import RouteContent from "../../components/RouteContent";
import AboutPage from "../../components/AboutPage";
import Journey from "../../components/Journey";
import VirtualLab from "../../components/VirtualLab";
import type { Metadata } from "next";
import { pageMetadata } from "../../lib/page-metadata";
import { pageGlobalData, pageSignals } from "../../lib/client-content";
type RouteProps = { params: Promise<{ segments?: string[] }> };
const aliases: Record<string, string | undefined> = {
  aboutMe: "about",
  news: "radar",
  lab: "labs",
  "news/weekly": "radar/weekly",
  "blog/a new milestone": "blog/a-new-milestone",
};
export const dynamicParams = false;
export function generateStaticParams() {
  return locales.flatMap((locale) =>
    [...getContent(locale).routes, ...Object.keys(aliases)].map((route) => ({
      segments: [
        ...(locale === "zh-CN" ? [] : [locale]),
        ...route.split("/").filter(Boolean),
      ],
    })),
  );
}
function read(segments?: string[]) {
  const { locale, route } = resolveSegments(segments);
  return { locale, route, data: getContent(locale) };
}
export async function generateMetadata({
  params,
}: RouteProps): Promise<Metadata> {
  const { locale, route } = resolveSegments((await params).segments);
  return pageMetadata(locale, route, getContent, getMessages(locale));
}
export default async function Page({ params }: RouteProps) {
  const { locale, route, data } = read((await params).segments);
  if (aliases[route])
    permanentRedirect(
      (locale === "zh-CN" ? "" : "/" + locale) + "/" + aliases[route],
    );
  if (!data.routes.includes(route)) notFound();
  const document = data.documents.find((d) => d.route === route) || null;
  const items = pageSignals(
    route.startsWith("news/daily/") ||
      /^docs\/(ai-apps|llm|embodied-ai)$/.test(route)
      ? data.dailyItems
      : data.items,
    route,
  );
  return (
    <Shell
      value={{
        locale,
        route,
        globalData: pageGlobalData(
          data.globalData,
          locale,
          route,
          document,
          route === "radar" ? data.items : items,
        ),
        items,
        readingIndexUrl:
          route === "reading" ? data.radarArchive.readingIndexUrl : undefined,
        searchUrl: data.searchUrl,
        sectionSearchUrl: data.sectionSearchUrl,
        radarArchive: ["radar", "radar/weekly"].includes(route)
          ? data.radarArchive
          : null,
        document: document ? toClientDocument(document) : null,
      }}
    >
      {document &&
      !document.frontMatter.landing &&
      ["docs", "blog"].includes(document.kind) ? (
        <RouteContent kind="document">
          <div
            className="prose"
            dangerouslySetInnerHTML={{ __html: document.html }}
          />
        </RouteContent>
      ) : route === "about" ? (
        <AboutPage />
      ) : route === "" ? (
        <RouteContent kind="profile" />
      ) : route === "explore" ? (
        <RouteContent kind="explore" />
      ) : route === "journey" ? (
        <Journey locale={locale} />
      ) : route === "journey/virtual-lab" ? (
        <VirtualLab locale={locale} />
      ) : (
        <RouteContent kind="views" />
      )}
    </Shell>
  );
}
