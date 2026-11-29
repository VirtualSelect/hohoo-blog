"""Replay the pinned dropout study with impaired simulated velocity feedback."""

import argparse
import csv
import gzip
import heapq
import io
import itertools
import json
import platform
import random
from collections import deque
from pathlib import Path

import mujoco
import numpy as np

import run as baseline


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "robustness_protocol.json"
COLUMNS = (*baseline.COLUMNS[:14], "local_sent_delay_ms", "local_capture_t", "local_vx", "local_vy", "local_used")


class LocalVelocityChannel:
    def __init__(self, profile, seed, period_ms):
        self.profile = profile
        self.period_ms = period_ms
        self.noise = random.Random(seed)
        self.pending = []
        self.latest = None

    def update(self, index, velocity):
        now_ms = index * self.period_ms
        noise = np.array([self.noise.gauss(0, 1), self.noise.gauss(0, 1)])
        delays = self.profile["delay_ms"]
        sent_delay = None
        if not any(start <= now_ms < end for start, end in self.profile["drop_ms"]):
            sent_delay = delays[index % len(delays)]
            sample = velocity.copy()
            if self.profile["noise_mps"]:
                sample += self.profile["noise_mps"] * noise
            heapq.heappush(self.pending, (now_ms + sent_delay, now_ms, sample))
        while self.pending and self.pending[0][0] <= now_ms:
            _, capture_ms, velocity = heapq.heappop(self.pending)
            if self.latest is None or capture_ms > self.latest[0]:
                self.latest = (capture_ms, velocity)
        return now_ms, sent_delay, self.latest


def episode(p, repo, control, dropout, seed, profile, noise_seed, target):
    model = mujoco.MjModel.from_xml_path(str(repo / baseline.STUDY / "scene.xml"))
    dt, limit = p["timestep"], p["force_limit"]
    model.opt.timestep = dt
    model.actuator_ctrlrange[:] = [-limit, limit]
    data = mujoco.MjData(model)
    mover = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "mover")
    model.body_mass[mover] *= p["mass"]
    model.body_inertia[mover] *= p["mass"]
    mujoco.mj_setConst(model, data)
    mujoco.mj_forward(model, data)

    period = round(p["control_period"] / dt)
    delay = round(p["delay"] / dt)
    steps = round(p["duration"] / dt)
    goal = np.asarray(p["goal"])
    local = LocalVelocityChannel(profile, noise_seed, round(1000 * p["control_period"]))
    noise = np.random.default_rng(seed)
    positions = deque()
    params = p["parameters"]
    estimator = control.Estimator(params["tau"])
    observed, capture, estimated = None, -1.0, np.zeros(2)
    force = np.zeros(2)
    stale = False

    with target.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            for tick in range(steps):
                t = tick * dt
                is_control = tick % period == 0
                local_fields = (None,) * 5
                if is_control:
                    sample = data.qpos[:2].copy() + noise.normal(0, p["noise"], 2)
                    drop = dropout != "none" and t >= p["drop_start"] - baseline.TIME_TOLERANCE and (
                        dropout == "permanent" or t < p["drop_end"] - baseline.TIME_TOLERANCE
                    )
                    if not drop:
                        positions.append((tick + delay, t, sample))
                    while positions and positions[0][0] <= tick:
                        _, capture, observed = positions.popleft()
                        estimated = estimator.update(capture, observed)
                    stale = observed is not None and t - capture > p["fresh_limit"] + baseline.TIME_TOLERANCE
                    now_ms, sent_delay, latest = local.update(tick // period, data.qvel[:2])
                    use_local = stale and latest is not None and now_ms - latest[0] <= profile["max_age_ms"]
                    measurement = (latest[0] / 1000, *latest[1]) if latest is not None else (None,) * 3
                    local_fields = (sent_delay, *measurement, int(use_local))
                    if stale:
                        force = np.clip(-p["braking_gain"] * latest[1], -limit, limit) if use_local else np.zeros(2)
                    elif observed is not None:
                        force = control.command(
                            goal, observed, estimated, params["kp"], params["kd"],
                            t - capture, "hold", limit, p["fresh_limit"], p["fade_end"],
                        )
                data.ctrl[:] = force
                mujoco.mj_step(model, data)
                writer.writerow((
                    (tick + 1) * dt, *data.qpos[:2], *data.qvel[:2], *force, int(is_control),
                    capture, *(observed if observed is not None else (0, 0)), *estimated, int(stale),
                    *local_fields,
                ))
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    prior_bytes = (HERE / "protocol.json").read_bytes()
    frozen = (HERE / PROTOCOL_NAME).read_bytes()
    prior, protocol = json.loads(prior_bytes), json.loads(frozen)
    prior_sha = baseline.sha256(prior_bytes)
    if protocol["baseline_protocol_sha256"] != prior_sha:
        raise ValueError("Prior experiment protocol changed")
    control, upstream = baseline.load_upstream(args.repo)
    baseline.validate_protocol(prior, args.repo)
    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    (output / PROTOCOL_NAME).write_bytes(frozen)
    names = [PROTOCOL_NAME]
    steps = 0
    for dropout, (profile_name, profile), seed in itertools.product(
        prior["dropouts"], protocol["profiles"].items(), protocol["seeds"],
    ):
        name = f"{dropout}__{profile_name}__{seed}.csv.gz"
        steps += episode(prior, args.repo, control, dropout, seed, profile,
                         protocol["local_noise_seed_offset"] + seed, output / name)
        names.append(name)
    manifest = {
        "baseline_protocol_sha256": prior_sha,
        "protocol_sha256": baseline.sha256(frozen),
        "runner_sha256": baseline.sha256(Path(__file__).read_bytes()),
        "baseline_runner_sha256": baseline.sha256((HERE / "run.py").read_bytes()),
        "upstream_commit": baseline.UPSTREAM_COMMIT,
        "upstream_files_sha256_lf": upstream,
        "environment": {
            "python": platform.python_version(), "mujoco": mujoco.__version__,
            "numpy": np.__version__, "platform": platform.platform(),
        },
        "trials": len(names) - 1,
        "physical_steps": steps,
        "files_sha256": {name: baseline.sha256((output / name).read_bytes()) for name in names},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{manifest['trials']} trials, {steps} physical steps")


if __name__ == "__main__":
    main()
