"""Draw the three braking figures from run.py and run_robustness.py outputs."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


INK = "#162b39"
MUTED = "#435a68"
GRID = "#e0e7eb"
TEAL = "#00776d"
ORANGE = "#ad411f"
PURPLE = "#644897"
SHADE = "#e1f3ee"
TRACE_STYLES = {
    "hold": ("Hold old force", ORANGE, "-"),
    "zero": ("Zero force", MUTED, (0, (6, 3))),
    "fade": ("Fade to zero", PURPLE, (0, (2, 2))),
    "brake-local-velocity": ("Ideal velocity brake", TEAL, "-"),
    "ideal": ("Ideal feedback", MUTED, (0, (5, 2))),
    "delay-40ms": ("40 ms feedback", TEAL, "-"),
    "noise-008": ("0.08 m/s noise", TEAL, "-"),
}


@dataclass(frozen=True)
class Trace:
    elapsed_ms: np.ndarray
    speed: np.ndarray
    resume_ms: int | None


def read_trace(folder, manifest, dropout, policy, seed, step_ms):
    name = f"{dropout}__{policy}__{seed}.csv.gz"
    compressed = (folder / name).read_bytes()
    if hashlib.sha256(compressed).hexdigest() != manifest["files_sha256"][name]:
        raise ValueError(f"Trace does not match its manifest: {name}")
    csv_text = gzip.decompress(compressed).decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    timestamps = np.array([round(float(row["t"]) * 1000) for row in rows])
    speed = np.array([math.hypot(float(row["vx"]), float(row["vy"])) for row in rows])
    if np.any(np.diff(timestamps) != step_ms) or not np.isfinite(speed).all():
        raise ValueError(f"Trace has an invalid physics clock or speed: {name}")

    # State is logged after integration. The control decision happened one step earlier.
    control = [(timestamp - step_ms, row["stale"] == "1") for timestamp, row in zip(timestamps, rows)
               if row["control_tick"] == "1"]
    start = next(t for t, stale in control if stale)
    resume = next((int(t - start) for t, stale in control if t > start and not stale), None)
    return Trace(timestamps - start, speed, resume)


def intervals(trace, threshold):
    """Give the spans of consecutive low-speed states before the next control mode."""
    mask = (trace.elapsed_ms >= 0) & (trace.speed <= threshold)
    if trace.resume_ms is not None:
        mask &= trace.elapsed_ms <= trace.resume_ms
    changes = np.diff(np.r_[False, mask, False].astype(int))
    return [(int(trace.elapsed_ms[start]), int(trace.elapsed_ms[stop - 1]))
            for start, stop in zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1))]


def speed_at(trace, elapsed_ms):
    index, = np.flatnonzero(trace.elapsed_ms == elapsed_ms)
    return trace.speed[index]


def heading(fig, title, subtitle, subtitle_y=.899):
    fig.text(.055, .952, title, fontsize=22, weight="bold", color=INK, va="top")
    fig.text(.055, subtitle_y, subtitle, fontsize=12.7, color=MUTED, va="top")


def axis_style(ax, xlim, ylim, y_ticks):
    ax.set(xlim=xlim, ylim=ylim, yticks=y_ticks)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0, labelsize=12, labelcolor=MUTED, pad=6)
    ax.grid(axis="y", color=GRID, linewidth=.85)
    ax.set_axisbelow(True)


def draw_trace(ax, trace, policy):
    label, color, style = TRACE_STYLES[policy]
    keep = np.ones(len(trace.elapsed_ms), dtype=bool)
    if trace.resume_ms is not None:
        keep &= trace.elapsed_ms <= trace.resume_ms
    line, = ax.plot(trace.elapsed_ms[keep] / 1000, trace.speed[keep], color=color,
                    linestyle=style, label=label, linewidth=2.4)
    return line


def draw_threshold(ax, threshold):
    ax.axhline(threshold, color=MUTED, linestyle=(0, (1, 3)), linewidth=1.2, zorder=1.5)


def fill_interval(ax, start, stop):
    ax.axvspan(start / 1000, stop / 1000, color=SHADE, zorder=0, lw=0)


def mark(ax, time_ms, trace, color):
    ax.scatter(time_ms / 1000, speed_at(trace, time_ms), s=54, color=color,
               zorder=5, edgecolors="white", linewidths=.8)


def save(fig, folder, name):
    fig.savefig(folder / name, dpi=200, facecolor="white")
    plt.close(fig)


def baseline_figure(traces, threshold, confirm_ms, folder):
    fig, (wide, detail) = plt.subplots(2, 1, figsize=(6.4, 6.55))
    fig.subplots_adjust(left=.16, right=.95, top=.76, bottom=.115, hspace=.50)
    heading(fig, "Braking after permanent loss", "Seed 73 · true planar speed (m/s)")
    axis_style(wide, (0, .8), (0, 1.7), (0, .4, .8, 1.2, 1.6))
    lines = [draw_trace(wide, trace, policy) for policy, trace in traces.items()]
    fig.legend(handles=lines, loc="upper left", bbox_to_anchor=(.045, .861),
               frameon=False, ncols=2, fontsize=12.4, columnspacing=1.55, handlelength=2.4)
    draw_threshold(wide, threshold)

    axis_style(detail, (.20, .80), (0, .12), (0, .04, .08, .12))
    detail.set_title("Threshold detail", loc="left", fontsize=13.7, weight="bold", color=INK, pad=9)
    trace = traces["brake-local-velocity"]
    start, _ = next((a, b) for a, b in intervals(trace, threshold) if b - a >= confirm_ms)
    confirmed = start + confirm_ms
    fill_interval(detail, start, confirmed)
    draw_threshold(detail, threshold)
    draw_trace(detail, traces["hold"], "hold")
    draw_trace(detail, trace, "brake-local-velocity")
    mark(detail, confirmed, trace, TEAL)
    detail.annotate(f"Confirmed\n+{confirmed / 1000:.3f} s", (confirmed / 1000, speed_at(trace, confirmed)),
                    xytext=(0, 28), textcoords="offset points", ha="center", va="bottom",
                    color=TEAL, fontsize=12, weight="bold",
                    arrowprops={"arrowstyle": "-", "color": TEAL, "linewidth": 1})
    detail.set_xlabel("Time since loss detection (s)", fontsize=13, color=INK, labelpad=8)
    save(fig, folder, "baseline-speed.png")


def delay_figure(pairs, threshold, confirm_ms, folder):
    fig, axes = plt.subplots(2, 1, figsize=(6.4, 6.65), sharex=True)
    fig.subplots_adjust(left=.16, right=.95, top=.735, bottom=.115, hspace=.41)
    recover = pairs[0][2].resume_ms
    if recover is None or any(ideal.resume_ms != recover or delayed.resume_ms != recover
                              for _, ideal, delayed in pairs):
        raise ValueError("Paired burst runs have different recovery times")
    heading(fig, "A short loss, two outcomes",
            f"True speed (m/s) · recovery at +{recover / 1000:.2f} s")
    for ax, (seed, ideal, delayed) in zip(axes, pairs):
        axis_style(ax, (.16, .56), (0, .12), (0, .04, .08, .12))
        ax.axvline(recover / 1000, color=MUTED, linewidth=1.2)
        draw_threshold(ax, threshold)
        start, end = max(intervals(delayed, threshold), key=lambda interval: interval[1] - interval[0])
        duration = end - start
        fill_interval(ax, start, end)
        lines = [draw_trace(ax, ideal, "ideal"), draw_trace(ax, delayed, "delay-40ms")]
        mark(ax, start, delayed, TEAL)
        if duration >= confirm_ms:
            mark(ax, start + confirm_ms, delayed, TEAL)
        outcome = "confirmed" if duration >= confirm_ms else "unconfirmed"
        ax.set_title(f"Seed {seed} · {duration / 1000:.3f} s low · {outcome}", loc="left",
                     fontsize=13.4, weight="bold", color=INK, pad=9)
    fig.legend(handles=lines, loc="upper left", bbox_to_anchor=(.045, .862),
               frameon=False, ncols=2, fontsize=12.4, columnspacing=1.55, handlelength=2.4)
    axes[-1].set_xticks((.2, .3, .4, .5))
    axes[-1].set_xlabel("Time since loss detection (s)", fontsize=13, color=INK, labelpad=8)
    save(fig, folder, "delay-speed.png")


def noise_figure(trace, threshold, confirm_ms, folder):
    fig, ax = plt.subplots(figsize=(6.4, 4.9))
    fig.subplots_adjust(left=.16, right=.95, top=.77, bottom=.16)
    heading(fig, "Low speed did not hold", "Seed 97 · 0.08 m/s noise per axis · true speed (m/s)", .871)
    axis_style(ax, (.25, 1.15), (0, .10), (0, .02, .04, .06, .08, .10))
    ax.set_xticks((.3, .5, .7, .9, 1.1))
    start, end = next((a, b) for a, b in intervals(trace, threshold) if b - a >= confirm_ms)
    confirmed = start + confirm_ms
    reexceed = next(int(t) for t, speed in zip(trace.elapsed_ms, trace.speed)
                    if t > end and speed > threshold)
    fill_interval(ax, start, confirmed)
    draw_threshold(ax, threshold)
    draw_trace(ax, trace, "noise-008")
    for t, color, label, offset in (
        (confirmed, TEAL, "Confirmed", (0, 88)),
        (reexceed, ORANGE, "Above threshold", (5, 42)),
    ):
        mark(ax, t, trace, color)
        ax.annotate(f"{label}\n+{t / 1000:.3f} s", (t / 1000, speed_at(trace, t)),
                    xytext=offset, textcoords="offset points", ha="center", va="bottom",
                    fontsize=12, weight="bold", color=color,
                    arrowprops={"arrowstyle": "-", "color": color, "linewidth": 1})
    ax.set_xlabel("Time since loss detection (s)", fontsize=13, color=INK, labelpad=8)
    save(fig, folder, "noise-reexceed.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path, help="directory produced by run.py")
    parser.add_argument("--robustness", required=True, type=Path, help="directory produced by run_robustness.py")
    parser.add_argument("--out", required=True, type=Path, help="PNG destination directory")
    args = parser.parse_args()
    baseline = json.loads((args.baseline / "manifest.json").read_bytes())
    robustness = json.loads((args.robustness / "manifest.json").read_bytes())
    if baseline["protocol_sha256"] != robustness["baseline_protocol_sha256"]:
        raise ValueError("The robustness and baseline outputs use different baseline protocols")
    protocol = baseline["protocol"]
    step = round(protocol["timestep"] * 1000)
    threshold = protocol["hold_speed_m_s"]
    confirm = round(protocol["hold_duration_s"] * 1000)

    traces = {
        policy: read_trace(args.baseline, baseline, "permanent", policy, 73, step)
        for policy in ("hold", "zero", "fade", "brake-local-velocity")
    }
    pairs = [(seed, read_trace(args.robustness, robustness, "burst", "ideal", seed, step),
              read_trace(args.robustness, robustness, "burst", "delay-40ms", seed, step))
             for seed in (73, 107)]
    noise = read_trace(args.robustness, robustness, "permanent", "noise-008", 97, step)
    args.out.mkdir(parents=True, exist_ok=True)
    baseline_figure(traces, threshold, confirm, args.out)
    delay_figure(pairs, threshold, confirm, args.out)
    noise_figure(noise, threshold, confirm, args.out)


if __name__ == "__main__":
    main()
