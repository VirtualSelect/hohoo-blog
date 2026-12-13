"use client";
import { useEffect, useState } from "react";
import { archiveView, validArchiveFile } from "../lib/radar-archive.mjs";

export default function useRadarArchive(initial, archive, options) {
  const [files, setFiles] = useState({});
  const [failed, setFailed] = useState(null);
  const view = archiveView(initial, archive, files, options);
  const index = files[archive.indexUrl];
  // A stable request key lets keystrokes that need the same set of files
  // reuse the in-flight fetch. Switching views cancels obsolete requests.
  const request = JSON.stringify(view.missing);
  const waiting = view.missing.length > 0;
  const error = failed === request;

  useEffect(() => {
    if (!waiting || error) return;
    const controller = new AbortController();
    const { signal } = controller;
    Promise.all(
      JSON.parse(request).map(async (url) => {
        const response = await fetch(url, { signal });
        if (!response.ok) throw new Error("Archive unavailable");
        const rows = await response.json();
        if (!validArchiveFile(rows, url, archive, initial, index))
          throw new Error("Invalid archive");
        return [url, rows];
      }),
    )
      .then((entries) => {
        if (!signal.aborted)
          setFiles((cache) => ({ ...cache, ...Object.fromEntries(entries) }));
      })
      .catch(() => {
        if (!signal.aborted) setFailed(request);
      });
    return () => controller.abort();
  }, [archive, initial, index, request, waiting, error]);

  return {
    ...view,
    waiting,
    status: error ? "error" : waiting ? "loading" : "idle",
    retry: () => setFailed(null),
  };
}
