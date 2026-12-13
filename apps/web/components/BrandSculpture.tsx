"use client";

import { useEffect, useRef, useState } from "react";
import type { BrandScene } from "./brand-sculpture-scene";
import { useText } from "./Shell";
import { designs, type ArtworkDesign } from "./theme-artwork-config";
import styles from "./BrandSculpture.module.css";

// The before-paint theme is already on <html>. Only the CSS background
// selected by that theme is fetched, even before React hydrates.
const poses = ["left", "front", "right"].map((pose) =>
  Object.fromEntries(
    designs.map((design) => [
      "--frame-" + design,
      `url("/media/hohoo/startrail-${design === "garden" ? "" : design + "-"}${pose}.webp")`,
    ]),
  ),
);

function currentDesign() {
  const design = document.documentElement.dataset.design as ArtworkDesign;
  return designs.includes(design) ? design : "garden";
}
const steps = {
  ArrowLeft: [-Math.PI / 12, 0],
  ArrowRight: [Math.PI / 12, 0],
  ArrowUp: [0, -0.12],
  ArrowDown: [0, 0.12],
} as const;
type Move = keyof typeof steps | "Home";

function apply(scene: BrandScene, move: Move) {
  if (move === "Home") scene.reset();
  else {
    const [dx, dy] = steps[move];
    scene.rotate(dx, dy);
  }
}

export default function BrandSculpture() {
  const t = useText();
  const host = useRef<HTMLSpanElement>(null);
  const scene = useRef<BrandScene | null>(null);
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const [attempt, setAttempt] = useState(0);
  // Coalesce gestures while loading. Never buffer a list of pointer events.
  const pending = useRef({ yaw: 0, pitch: 0, pose: 0 });
  const [status, setStatus] = useState<
    "idle" | "loading" | "ready" | "fallback"
  >("idle");
  const [pose, setPose] = useState(0);
  const live = status === "ready";
  const loading = status === "loading";

  function load() {
    setStatus("loading");
    setAttempt((attempt) => attempt + 1);
  }

  function queue(dx: number, dy: number, direction: number) {
    const view = pending.current;
    view.yaw += dx;
    view.pitch = Math.max(-0.4, Math.min(0.33, view.pitch + dy));
    view.pose = (view.pose + direction + poses.length) % poses.length;
    if (status === "idle") load();
  }

  function turn(move: Move) {
    if (scene.current) {
      apply(scene.current, move);
      return;
    }
    const direction = move === "ArrowLeft" || move === "ArrowUp" ? -1 : 1;
    if (move === "Home") {
      pending.current = { yaw: 0, pitch: 0, pose: 0 };
    } else {
      const [x, y] = steps[move];
      queue(x, y, direction);
    }
    if (status === "fallback") setPose(pending.current.pose);
  }

  useEffect(() => {
    if (!attempt || !host.current) return;
    const surface = host.current;
    const controller = new AbortController();
    const { signal } = controller;
    // Give every mount its own canvas, even when the route is restored from cache.
    const canvas = document.createElement("canvas");
    const observer = new MutationObserver(() => {
      scene.current?.setDesign(currentDesign());
    });
    function release() {
      window.clearTimeout(timer);
      observer.disconnect();
      canvas.removeEventListener("webglcontextlost", fallback);
      scene.current?.dispose();
      scene.current = null;
      canvas.remove();
    }
    function fallback() {
      if (signal.aborted) return;
      controller.abort();
      release();
      setStatus("fallback");
      setPose(pending.current.pose);
    }
    const timer = window.setTimeout(fallback, 12000);
    const outline = fetch("/brand/hohoo-startrail-mark.svg", { signal }).then(
      (response) => {
        if (!response.ok) throw new Error("Startrail mark unavailable");
        return response.text();
      },
    );
    Promise.all([import("./brand-sculpture-scene"), outline])
      .then(([{ createBrandScene }, svg]) => {
        if (signal.aborted) return;
        canvas.addEventListener("webglcontextlost", fallback);
        scene.current = createBrandScene(canvas, svg, currentDesign());
        observer.observe(document.documentElement, {
          attributes: true,
          attributeFilter: ["data-design"],
        });
        surface.appendChild(canvas);
        window.clearTimeout(timer);
        const { yaw, pitch } = pending.current;
        scene.current.rotate(yaw, pitch);
        setStatus("ready");
      })
      .catch(fallback);
    return () => {
      controller.abort();
      release();
    };
  }, [attempt]);

  const label = t(
    "星轨 H，双环与星芒环绕的立体标志，配色随主题变化",
    "Startrail H, a three-dimensional monogram with twin orbits and a star. Its finish follows the theme",
    "星軌 H，雙環與星芒環繞的立體標誌，配色隨主題變化",
  );
  const action = loading
    ? t("准备中 · 复位", "Loading · Reset", "準備中 · 復位")
    : live
      ? t("拖动查看 · 复位", "Drag to turn · Reset", "拖動查看 · 復位")
      : status === "fallback"
        ? t("静帧 · 复位", "Still views · Reset", "靜幀 · 復位")
        : t("转动星轨 H", "Turn Startrail H", "轉動星軌 H");
  return (
    <figure
      className={styles.figure}
      onKeyDown={(event) => {
        if (event.altKey || event.metaKey || event.ctrlKey) return;
        if (event.key === "Home" || Object.hasOwn(steps, event.key)) {
          event.preventDefault();
          turn(event.key as Move);
        }
      }}
    >
      <button
        className={styles.stage}
        type="button"
        aria-label={
          label +
          t(
            "。点击或用方向键转动，Home 复位。",
            ". Click or use arrow keys to turn. Home resets the view.",
            "。點擊或用方向鍵轉動，Home 復位。",
          )
        }
        aria-keyshortcuts="ArrowLeft ArrowRight ArrowUp ArrowDown Home"
        aria-busy={loading}
        onClick={(event) => {
          if (!event.detail || !drag.current?.moved) turn("ArrowRight");
        }}
        onPointerDown={(event) => {
          if (!event.isPrimary || event.button !== 0) return;
          drag.current = { x: event.clientX, y: event.clientY, moved: false };
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={(event) => {
          const start = drag.current;
          if (!start || !event.currentTarget.hasPointerCapture(event.pointerId))
            return;
          const dx = event.clientX - start.x,
            dy = event.clientY - start.y;
          if (!start.moved && Math.hypot(dx, dy) < 4) return;
          // A vertical swipe should not load WebGL on the way to the projects.
          if (
            !start.moved &&
            event.pointerType === "touch" &&
            Math.abs(dy) > Math.abs(dx)
          )
            return;
          if (scene.current) scene.current.rotate(dx * 0.009, dy * 0.006);
          else if (status !== "fallback")
            queue(dx * 0.009, dy * 0.006, start.moved ? 0 : dx < 0 ? -1 : 1);
          else if (!start.moved) turn(dx < 0 ? "ArrowLeft" : "ArrowRight");
          drag.current = { x: event.clientX, y: event.clientY, moved: true };
        }}
      >
        <span
          className={styles.poster}
          style={poses[pose]}
          aria-hidden="true"
        />
        <span ref={host} aria-hidden="true" />
      </button>
      <figcaption className={styles.controls}>
        <button
          type="button"
          aria-label={t("向左转动", "Turn left", "向左轉動")}
          onClick={() => turn("ArrowLeft")}
        >
          ←
        </button>
        <button
          type="button"
          onClick={() => turn(status === "idle" ? "ArrowRight" : "Home")}
          aria-live="polite"
        >
          {action}
        </button>
        <button
          type="button"
          aria-label={t("向右转动", "Turn right", "向右轉動")}
          onClick={() => turn("ArrowRight")}
        >
          →
        </button>
        {status === "fallback" && (
          <button type="button" onClick={load}>
            {t("重试 3D", "Retry 3D", "重試 3D")}
          </button>
        )}
      </figcaption>
    </figure>
  );
}
