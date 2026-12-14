"use client";
import { useEffect, useState } from "react";
import { readSavedSignals, savedSignalIds } from "../lib/reading-archive.mjs";
import { useSite } from "../runtime/context";

export default function useSavedSignals(saved) {
  const { locale, readingIndexUrl } = useSite();
  const ids = savedSignalIds(saved);
  const source = locale + ":" + readingIndexUrl;
  const [result, setResult] = useState(null);
  // Keep only the saved records that have been read during this visit. A
  // status change, removal or retry need not reload other successful shards.
  const cache = result?.source === source ? result : null;
  const key = ids.join(",");
  const error = cache?.failed === key;
  const pending = error
    ? ""
    : ids.filter((id) => !cache?.entries.has(id)).join(",");
  useEffect(() => {
    if (!pending) return;
    const controller = new AbortController();
    const requested = pending.split(",");
    let active = true;
    const timer = setTimeout(() => controller.abort(), 12000);
    function settle(items) {
      if (!active) return;
      setResult((previous) => {
        const entries = new Map(
          previous?.source === source ? previous.entries : [],
        );
        for (const item of items) entries.set(item.id, item);
        return {
          source,
          entries,
          failed: items.length < requested.length ? key : null,
        };
      });
    }
    readSavedSignals(readingIndexUrl, locale, requested, controller.signal)
      .then(settle, () => settle([]))
      .finally(() => clearTimeout(timer));
    return () => {
      active = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [key, pending, source, locale, readingIndexUrl]);
  return {
    items: ids.map((id) => cache?.entries.get(id)).filter(Boolean),
    loading: Boolean(pending),
    error,
    retry: () => setResult((previous) => ({ ...previous, failed: null })),
  };
}
