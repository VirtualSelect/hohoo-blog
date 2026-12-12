"use client";

import { useEffect, useRef, useState } from "react";
import type { BrandScene } from "./brand-sculpture-scene";
import { useText } from "./Shell";
import styles from "./BrandSculpture.module.css";

const poses = ["left", "front", "right"];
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
  const [firstMove, setFirstMove] = useState<Move | null>(null);
  const [status, setStatus] = useState<
    "idle" | "loading" | "ready" | "fallback"
  >("idle");
  const [pose, setPose] = useState(0);
  const live = status === "ready";
  const loading = status === "loading";

  function turn(move: Move) {
    if (scene.current) apply(scene.current, move);
    else if (status === "fallback") {
      const delta = move === "ArrowLeft" || move === "ArrowUp" ? -1 : 1;
      setPose((index) =>
        move === "Home" ? 0 : (index + delta + poses.length) % poses.length,
      );
    } else if (status === "idle" && move !== "Home") {
      setStatus("loading");
      setFirstMove(move);
    }
  }

  useEffect(() => {
    if (!firstMove || !host.current) return;
    const surface = host.current;
    const controller = new AbortController();
    const { signal } = controller;
    // Give every mount its own canvas, even when the route is restored from cache.
    const canvas = document.createElement("canvas");
    function release() {
      canvas.removeEventListener("webglcontextlost", fallback);
      scene.current?.dispose();
      scene.current = null;
      canvas.remove();
    }
    function fallback() {
      if (signal.aborted) return;
      release();
      setStatus("fallback");
      setPose(firstMove === "ArrowLeft" || firstMove === "ArrowUp" ? 2 : 1);
    }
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
        scene.current = createBrandScene(canvas, svg);
        surface.appendChild(canvas);
        apply(scene.current, firstMove);
        setStatus("ready");
      })
      .catch(fallback);
    return () => {
      controller.abort();
      release();
    };
  }, [firstMove]);

  const label = t(
    "星轨 H，带金色轨道的墨绿色立体标志",
    "Startrail H, a dark green monogram with a gold orbit",
    "星軌 H，帶金色軌道的墨綠色立體標誌",
  );
  const action = loading
    ? t("准备中…", "Loading…", "準備中…")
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
          else if (!start.moved) turn(dx < 0 ? "ArrowLeft" : "ArrowRight");
          drag.current = { x: event.clientX, y: event.clientY, moved: true };
        }}
      >
        <img
          src={`/media/hohoo/startrail-${poses[pose]}.webp`}
          alt={label}
          draggable={false}
          width={1440}
          height={1215}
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
      </figcaption>
    </figure>
  );
}
