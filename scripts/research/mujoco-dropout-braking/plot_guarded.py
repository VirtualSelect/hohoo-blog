"""Draw the seed-2017 speed and force comparisons from the frozen guarded matrix."""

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


BASELINE_SHA256 = "eff5de68049c8e4184b191669238ece2914ecd0b872e9f5dc997f41560483657"
STAGED_SHA256 = "d9d29859c548cabbf143824472e4d0dce976e7fa55b19177f69df1eb33a9e4c1"
STEP_MS = 2
THRESHOLD = .04
CONFIRM_MS = 300
SEED = 2017
OLD = "impulse-hold"
TAPER = "taper-estimate"
CAP = "cap-relative"
COMBINED = "relative-margin"
INK = "#162b39"
MUTED = "#435a68"
GRID = "#dfe6ea"
SHADE = "#e1f3ee"
ORANGE = "#ad411f"
PURPLE = "#68468d"
BLUE = "#375f98"
TEAL = "#00776d"
STYLES = {
    OLD: ("Original hold", ORANGE, "-"),
    TAPER: ("Speed taper only", PURPLE, (0, (4, 2))),
    CAP: ("Relative cap only", BLUE, (0, (1, 2))),
    COMBINED: ("Cap + margin taper", TEAL, "-"),
}


@dataclass(frozen=True)
class Trace:
    time_ms: np.ndarray
    speed: np.ndarray
    decision_ms: np.ndarray
    damping_x: np.ndarray
    position_x: np.ndarray
    power_mw: np.ndarray
    loss_ms: int

    def speed_at(self, time_ms):
        index, = np.flatnonzero(self.time_ms == time_ms)
        return self.speed[index]


def verified(folder, name, expected):
    content = (folder / name).read_bytes()
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {name}")
    return content


def read_trace(folder, manifest, policy):
    name = f"permanent__noise-008__{policy}__{SEED}.csv.gz"
    expected = {"dropout": "permanent", "noise": "noise-008", "policy": policy, "seed": SEED, "file": name}
    if expected not in manifest["trials"]:
        raise ValueError(f"Missing frozen matrix case: {name}")
    digest = manifest["files_sha256"][name]
    raw = verified(folder, name, digest)
    rows = list(csv.DictReader(io.StringIO(gzip.decompress(raw).decode("utf-8"))))
    time = np.array([round(float(row["t"]) * 1000) for row in rows])
    if not np.array_equal(time, np.arange(STEP_MS, 4000 + STEP_MS, STEP_MS)):
        raise ValueError(f"Inconsistent physical clock: {name}")
    velocity = np.array([[float(row["vx"]), float(row["vy"])] for row in rows])
    speed = np.hypot(velocity[:, 0], velocity[:, 1])
    start = next(index for index, row in enumerate(rows) if row["stale"] == "1")
    if rows[start]["control_tick"] != "1" or not all(row["stale"] == "1" for row in rows[start:]):
        raise ValueError(f"Unexpected permanent-loss interval: {name}")
    hold = np.array([index for index, row in enumerate(rows) if row["stage"] == "4"], dtype=int)
    if not len(hold) or any(rows[index]["control_tick"] != "1" for index in hold):
        raise ValueError(f"Missing or misaligned hold commands: {name}")
    commands = np.array([[float(rows[index][key]) for key in ("fx", "fy")] for index in hold])
    # A force on row i drove the step ending at t[i]. Its update samples the state at t[i-1].
    power = 1000 * np.einsum("ij,ij->i", commands, velocity[hold - 1])
    damping_x = np.array([-4 * float(rows[index]["filtered_vx"]) for index in hold])
    position_x = np.array([float(rows[index]["position_force_x_n"]) for index in hold])
    if not all(np.isfinite(data).all() for data in (speed, power, damping_x, position_x)):
        raise ValueError(f"Non-finite physical evidence: {name}")
    print(f"{digest}  {name}")
    return Trace(time, speed, time[hold] - STEP_MS, damping_x, position_x, power, int(time[start] - STEP_MS))


def confirmation(trace):
    low = (trace.time_ms > trace.loss_ms) & (trace.speed <= THRESHOLD)
    switches = np.diff(np.r_[False, low, False].astype(int))
    interval = next((start, stop) for start, stop in zip(np.flatnonzero(switches == 1), np.flatnonzero(switches == -1))
                    if trace.time_ms[stop - 1] - trace.time_ms[start] >= CONFIRM_MS)
    start = int(trace.time_ms[interval[0]])
    return start, start + CONFIRM_MS


def recurrence(trace, confirmed_ms, end_ms):
    above = ((trace.time_ms > confirmed_ms) & (trace.time_ms <= end_ms) & (trace.speed > THRESHOLD))
    first = np.flatnonzero(above)
    return int(trace.time_ms[first[0]]) if len(first) else None


def heading(fig, title, subtitle):
    fig.text(.058, .952, title, fontsize=22, weight="bold", color=INK, va="top")
    fig.text(.058, .902, subtitle, fontsize=12.8, color=MUTED, va="top")


def style_axis(ax, title, xlim, ylim, xticks, yticks):
    ax.set(xlim=xlim, ylim=ylim, xticks=xticks, yticks=yticks)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0, labelsize=12, labelcolor=MUTED, pad=6)
    ax.grid(axis="y", color=GRID, linewidth=.85)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", fontsize=14, weight="bold", color=INK, pad=9)


def legend(fig, lines):
    fig.legend(handles=lines, loc="upper left", bbox_to_anchor=(.048, .870), frameon=False,
               ncols=2, fontsize=12.2, columnspacing=1.55, handlelength=2.35)


def save(fig, folder, name):
    fig.savefig(folder / name, dpi=200, facecolor="white")
    plt.close(fig)


def speed_figure(traces, followup_ms, folder):
    intervals = {confirmation(trace) for trace in traces.values()}
    (start_ms, confirm_ms), = intervals
    finish_ms = confirm_ms + followup_ms
    old_cross = recurrence(traces[OLD], confirm_ms, finish_ms)
    taper_cross = recurrence(traces[TAPER], confirm_ms, finish_ms)
    if old_cross is None or taper_cross is None or any(
        recurrence(traces[policy], confirm_ms, finish_ms) is not None for policy in (CAP, COMBINED)
    ):
        raise ValueError("The four seed-2017 threshold outcomes differ from the frozen comparison")

    fig, (detail, span) = plt.subplots(2, 1, figsize=(6.4, 7.1))
    fig.subplots_adjust(left=.155, right=.95, top=.72, bottom=.105, hspace=.41)
    heading(fig, "Crossing 0.04 m/s again", "Seed 2017 · true planar speed (m/s)")
    style_axis(detail, "Confirmation and first crossings", (.73, 1.53), (0, .055),
               (.8, 1.0, 1.2, 1.4), (0, .02, .04))
    style_axis(span, "Two seconds after confirmation", (1.02, 3.09), (0, .05),
               (1.1, 1.5, 2.0, 2.5, 3.0), (0, .02, .04))
    detail.axvspan(start_ms / 1000, confirm_ms / 1000, color=SHADE, zorder=0, lw=0)
    span.axvspan(confirm_ms / 1000, finish_ms / 1000, color="#edf5f3", zorder=0, lw=0)
    for ax in (detail, span):
        ax.axvline(confirm_ms / 1000, color=TEAL, alpha=.55, linestyle=(0, (4, 3)), lw=1.2)
        ax.axhline(THRESHOLD, color=MUTED, linestyle=(0, (1, 3)), lw=1.3)
        lines = []
        for policy, trace in traces.items():
            label, color, line_style = STYLES[policy]
            line, = ax.plot(trace.time_ms / 1000, trace.speed, label=label, color=color,
                            linestyle=line_style, linewidth=2.4)
            lines.append(line)
    legend(fig, lines)
    detail.text(confirm_ms / 1000, .051, f"Confirmed at {confirm_ms / 1000:.3f} s", color=TEAL,
                ha="center", va="center", fontsize=11.7, weight="bold")
    for policy, crossing, marker in ((OLD, old_cross, "o"), (TAPER, taper_cross, "D")):
        detail.scatter(crossing / 1000, traces[policy].speed_at(crossing), s=46, marker=marker,
                       color=STYLES[policy][1], zorder=6, edgecolors="white", linewidths=.7)
    detail.annotate(f"{taper_cross / 1000:.3f} / {old_cross / 1000:.3f} s",
                    (old_cross / 1000, THRESHOLD), xytext=(5, 17), textcoords="offset points",
                    color=INK, ha="center", va="bottom", fontsize=10.8, weight="bold",
                    arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": .85})
    span.set_xlabel("Simulation time (s)", fontsize=13, color=INK, labelpad=8)
    save(fig, folder, "seed-2017-speed.png")


def force_figure(traces, folder):
    focus_ms = 1320
    fig, (force, power) = plt.subplots(2, 1, figsize=(6.4, 7.0), sharex=True)
    fig.subplots_adjust(left=.17, right=.95, top=.72, bottom=.12, hspace=.40)
    heading(fig, "When hold adds energy", "Seed 2017 · original hold and combined guard")
    span = (1.16, 1.48)
    xticks = (1.16, 1.24, 1.32, 1.40, 1.48)
    style_axis(force, "X-axis force terms (N)", span, (-.082, .062), xticks, (-.08, -.04, 0, .04))
    style_axis(power, "Net planar power (mW)", span, (-.25, 2.13), xticks, (0, 1, 2))
    for ax in (force, power):
        ax.axhline(0, color=MUTED, linewidth=1.05, linestyle=(0, (1, 3)))
        ax.axvline(focus_ms / 1000, color=MUTED, linewidth=1.05, alpha=.75, linestyle=(0, (4, 3)))
    lines = []
    for policy, shorthand in ((OLD, "Original"), (COMBINED, "Combined")):
        color = STYLES[policy][1]
        trace = traces[policy]
        show = (trace.decision_ms >= 1140) & (trace.decision_ms <= 1500)
        t = trace.decision_ms[show] / 1000
        for values, kind, line_style in ((trace.position_x, "position", "-"),
                                         (trace.damping_x, "damping", (0, (4, 2)))):
            line, = force.step(t, values[show], where="post", color=color, linestyle=line_style,
                               linewidth=2.25, label=f"{shorthand} · {kind}")
            lines.append(line)
        power.plot(t, trace.power_mw[show], color=color, linewidth=2.1, marker="o", markersize=3.5)
        index, = np.flatnonzero(trace.decision_ms == focus_ms)
        value = trace.power_mw[index]
        power.scatter(focus_ms / 1000, value, s=54, color=color, zorder=6, edgecolors="white", linewidths=.8)
        power.annotate(f"{shorthand} {value:+.3f}", (focus_ms / 1000, value),
                       xytext=(12, 18 if policy == OLD else 8), textcoords="offset points",
                       fontsize=11.5, color=color, weight="bold", va="bottom",
                       arrowprops={"arrowstyle": "-", "color": color, "linewidth": .85})
    legend(fig, lines)
    power.set_xlabel("Simulation time at control update (s)", fontsize=13, color=INK, labelpad=8)
    fig.text(.158, .022, "Power uses true velocity before each control update.", fontsize=10.6, color=MUTED)
    save(fig, folder, "seed-2017-force.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path, help="directory with guarded matrix trajectories")
    parser.add_argument("--out", required=True, type=Path, help="new PNG destination directory")
    args = parser.parse_args()
    manifest = json.loads((args.run / "manifest.json").read_bytes())
    if (manifest["phase"] != "matrix" or manifest["baseline_protocol_sha256"] != BASELINE_SHA256
            or manifest["staged_protocol_sha256"] != STAGED_SHA256):
        raise ValueError("Expected the guarded matrix computed with the pinned baseline and staged protocols")
    name = "guarded_protocol.json"
    if manifest["files_sha256"][name] != manifest["protocol_sha256"]:
        raise ValueError("The matrix does not identify a single protocol snapshot")
    protocol = json.loads(verified(args.run, name, manifest["protocol_sha256"]))
    if protocol["baseline_protocol_sha256"] != BASELINE_SHA256 or protocol["staged_protocol_sha256"] != STAGED_SHA256:
        raise ValueError("The protocol and run manifest disagree on their historical inputs")
    traces = {policy: read_trace(args.run, manifest, policy) for policy in STYLES}
    args.out.mkdir(parents=True, exist_ok=False)
    followup_ms = round(1000 * protocol["evaluation"]["post_window_s"])
    speed_figure(traces, followup_ms, args.out)
    force_figure(traces, args.out)


if __name__ == "__main__":
    main()
