"use client";
import dynamic from "next/dynamic";
import type { PropsWithChildren } from "react";
const Document = dynamic(() => import("./Document"));
const Views = dynamic(() => import("./Views"));
const ProfilePage = dynamic(() => import("./ProfilePage"));
const Home = dynamic(() => import("./Home"));

// Keep SSR content while separating independent page families into route chunks.
export default function RouteContent({
  kind,
  children,
}: PropsWithChildren<{ kind: "document" | "views" | "profile" | "explore" }>) {
  if (kind === "profile") return <ProfilePage />;
  if (kind === "explore") return <Home />;
  if (kind === "document") return <Document>{children}</Document>;
  return <Views />;
}
