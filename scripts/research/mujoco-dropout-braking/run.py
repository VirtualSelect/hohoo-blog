"""Run a frozen MuJoCo dropout comparison with or without a fresh local sensor."""

import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import itertools
import json
import math
import platform
import subprocess
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

UPSTREAM_COMMIT = "335e756bb7e86ded9128b7c9b978636a4069fa61"
SELECTION_COMMIT = "1d1faab57e20b352761e9abc736c6d277b505e6b"
SELECTION_BLOB = "910d68ef256540a902d1c61b2fd158b9cf62ed7a"
STUDY = Path("experiments/planar_reliability")
SELECTION = Path("evidence/planar-reliability-20261011/selection.json")
POLICIES = ("hold", "zero", "fade", "brake-local-velocity", "brake-no-velocity")
COLUMNS = (
    "t", "x", "y", "vx", "vy", "fx", "fy", "control_tick", "capture_t",
    "observed_x", "observed_y", "estimated_vx", "estimated_vy", "stale",
    "local_capture_t", "local_vx", "local_vy",
)
TIME_TOLERANCE = 1e-9


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def load_upstream(repo):
    if git(repo, "rev-parse", "HEAD").decode().strip() != UPSTREAM_COMMIT:
        raise ValueError(f"companion checkout must be at {UPSTREAM_COMMIT}")
    if git(repo, "rev-parse", f"HEAD:{SELECTION.as_posix()}").decode().strip() != SELECTION_BLOB:
        raise ValueError("archived controller selection has a different Git blob")

    paths = [STUDY / name for name in ("scene.xml", "control.py", "run.py", "protocol.json")]
    paths.extend((
        Path("experiments/planar_velocity_estimation/estimator.py"),
        Path("requirements-lock.txt"), SELECTION,
    ))
    hashes = {}
    for path in paths:
        local = (repo / path).read_bytes().replace(b"\r\n", b"\n")
        pinned = git(repo, "show", f"HEAD:{path.as_posix()}").replace(b"\r\n", b"\n")
        if local != pinned:
            raise ValueError(f"local source differs from the pinned checkout: {path}")
        hashes[path.as_posix()] = sha256(local)

    spec = importlib.util.spec_from_file_location("pinned_planar_control", repo / STUDY / "control.py")
    control = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(control)
    return control, hashes


def validate_protocol(p, repo):
    baseline = json.loads((repo / STUDY / "protocol.json").read_text())
    selected = json.loads((repo / SELECTION).read_text())["selected"]
    fixed = {
        **{key: baseline[key] for key in (
            "timestep", "control_period", "duration", "drop_start", "drop_end",
            "fresh_limit", "fade_end", "force_limit", "dropouts", "success",
        )},
        "version": 1,
        "upstream_commit": UPSTREAM_COMMIT,
        "selection_commit": SELECTION_COMMIT,
        "parameters": selected,
        "seeds": baseline["holdout_seeds"],
        "policies": list(POLICIES),
        "mass": 1.0,
        "goal": [0.6, 0],
        "delay": 0.04,
        "noise": 0.003,
        "braking_gain": selected["kd"],
        "hold_speed_m_s": baseline["success"]["speed_m_s"],
        "hold_duration_s": baseline["success"]["last_seconds"],
        "smoke": {
            "seed": 73,
            "dropout": "permanent",
            "policy": "zero",
            "fresh_limits": [0.09, 0.10],
            "expected_trigger_s": [0.48, 0.50],
        },
    }
    for key, expected in fixed.items():
        if p.get(key) != expected:
            raise ValueError(f"{key} differs from the frozen study value: {expected!r}")
    if (mujoco.__version__, np.__version__) != ("3.3.7", "2.2.6"):
        raise ValueError("run with the pinned MuJoCo 3.3.7 and NumPy 2.2.6")


@dataclass(frozen=True)
class LocalVelocitySample:
    capture_t: float
    velocity: np.ndarray


def read_ideal_local_velocity(data, capture_t):
    # Only this simulated sensor reads the current physical state for control.
    return LocalVelocitySample(capture_t, data.qvel[:2].copy())


def brake(sample, decision_t, gain, limit):
    if (
        sample is None
        or not math.isclose(sample.capture_t, decision_t, abs_tol=TIME_TOLERANCE, rel_tol=0)
        or not np.isfinite(sample.velocity).all()
    ):
        return np.zeros(2), None
    return np.clip(-gain * sample.velocity, -limit, limit), sample


def episode(p, repo, control, dropout, policy, seed, target, fresh_limit):
    # These model settings, delayed pose queue, estimator and control law match
    # the pinned episode. The two brake policies only differ at stale decisions.
    model = mujoco.MjModel.from_xml_path(str(repo / STUDY / "scene.xml"))
    dt, limit = p["timestep"], p["force_limit"]
    model.opt.timestep = dt
    model.actuator_ctrlrange[:] = [-limit, limit]
    data = mujoco.MjData(model)
    body = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "mover")
    model.body_mass[body] *= p["mass"]
    model.body_inertia[body] *= p["mass"]
    mujoco.mj_setConst(model, data)
    mujoco.mj_forward(model, data)

    rng = np.random.default_rng(seed)
    queue = deque()
    estimator = control.Estimator(p["parameters"]["tau"])
    observed, capture, estimated = None, -1.0, np.zeros(2)
    force = np.zeros(2)
    stale = False
    first_stale = None
    period = round(p["control_period"] / dt)
    delay = round(p["delay"] / dt)
    steps = round(p["duration"] / dt)
    goal = np.asarray(p["goal"])

    with target.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            for tick in range(steps):
                t = tick * dt
                is_control = tick % period == 0
                used = None
                if is_control:
                    # Draw the same random values even on dropped measurements.
                    sample = data.qpos[:2].copy() + rng.normal(0, p["noise"], 2)
                    drop = dropout != "none" and t >= p["drop_start"] - TIME_TOLERANCE and (
                        dropout == "permanent" or t < p["drop_end"] - TIME_TOLERANCE
                    )
                    if not drop:
                        queue.append((tick + delay, t, sample))
                    while queue and queue[0][0] <= tick:
                        _, capture, observed = queue.popleft()
                        estimated = estimator.update(capture, observed)
                    stale = observed is not None and t - capture > fresh_limit + TIME_TOLERANCE
                    if stale and first_stale is None:
                        first_stale = t
                    if stale and policy.startswith("brake-"):
                        local = read_ideal_local_velocity(data, t) if policy == "brake-local-velocity" else None
                        force, used = brake(local, t, p["braking_gain"], limit)
                    elif observed is not None:
                        force = control.command(
                            goal, observed, estimated, p["parameters"]["kp"], p["parameters"]["kd"],
                            t - capture, policy if policy in POLICIES[:3] else "hold", limit,
                            fresh_limit, p["fade_end"],
                        )
                data.ctrl[:] = force
                mujoco.mj_step(model, data)
                writer.writerow((
                    (tick + 1) * dt, *data.qpos[:2], *data.qvel[:2], *force, int(is_control),
                    capture, *(observed if observed is not None else (0, 0)), *estimated, int(stale),
                    *((used.capture_t, *used.velocity) if used is not None else (None, None, None)),
                ))

    return {
        "file": target.name, "dropout": dropout, "policy": policy, "seed": seed,
        "rows": steps, "first_stale_s": first_stale,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path, help="pinned companion Git checkout")
    parser.add_argument("--out", required=True, type=Path, help="new evidence directory")
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("protocol.json"))
    args = parser.parse_args()
    raw_protocol = args.protocol.read_bytes()
    p = json.loads(raw_protocol)
    repo = args.repo.resolve()
    control, source_hashes = load_upstream(repo)
    validate_protocol(p, repo)
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    (out / "protocol.json").write_bytes(raw_protocol)

    smoke = []
    for index, (limit, expected) in enumerate(zip(p["smoke"]["fresh_limits"], p["smoke"]["expected_trigger_s"])):
        case = p["smoke"]
        result = episode(p, repo, control, case["dropout"], case["policy"], case["seed"],
                         out / f"smoke__{index}.csv.gz", limit)
        if result["first_stale_s"] is None or not math.isclose(result["first_stale_s"], expected, abs_tol=TIME_TOLERANCE):
            raise ValueError(f"threshold check failed: {result}, expected {expected}")
        smoke.append({**result, "fresh_limit": limit, "expected_trigger_s": expected})

    trials = [
        episode(p, repo, control, dropout, policy, seed,
                out / f"{dropout}__{policy}__{seed}.csv.gz", p["fresh_limit"])
        for dropout, policy, seed in itertools.product(p["dropouts"], p["policies"], p["seeds"])
    ]
    manifest = {
        "version": 1,
        "protocol": p,
        "protocol_sha256": sha256(raw_protocol),
        "upstream_commit": UPSTREAM_COMMIT,
        "selection_commit": SELECTION_COMMIT,
        "selection_git_blob": SELECTION_BLOB,
        "upstream_files_sha256_lf": source_hashes,
        "driver_sha256_lf": sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
        "environment": {
            "python": platform.python_version(), "mujoco": mujoco.__version__,
            "numpy": np.__version__, "platform": platform.platform(),
        },
        "trials": trials,
        "smoke": smoke,
        "files_sha256": {name: sha256((out / name).read_bytes()) for name in sorted(
            ["protocol.json", *(row["file"] for row in trials + smoke)],
        )},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{len(trials)} trials, {sum(row['rows'] for row in trials)} physical steps, {len(smoke)} threshold checks")


if __name__ == "__main__":
    main()
