"""Run the frozen staged-braking matrix or held-out evaluation."""

import argparse
import csv
import gzip
import io
import itertools
import json
import math
import platform
import re
from collections import deque
from pathlib import Path

import mujoco
import numpy as np

import run as baseline
import run_robustness as robustness
import run_sustained as sustained


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "staged_protocol.json"
COLUMNS = (*sustained.COLUMNS, "stage", "hold_x_m", "hold_y_m")
LOW_STAGES = {"staged": 2, "coast": 3, "hold": 4}


def check_protocol(protocol, prior, previous, prior_sha, previous_sha):
    policies = {"k4-ema80": {"observer": "ema", "mode": "constant", "brake_gain": 4}}
    policies.update({
        f"{observer}-{mode}": {"observer": observer, "mode": mode, "brake_gain": 10}
        for observer in ("ema", "impulse") for mode in ("constant", *LOW_STAGES)
    })
    expected = {
        "version": 1,
        "baseline_protocol_sha256": prior_sha,
        "sustained_protocol_sha256": previous_sha,
        "development_seeds": [*previous["development_seeds"], 1035, 1038, 1059],
        "holdout_seeds": list(range(2000, 2060)),
        "local_noise_seed_offset": previous["local_noise_seed_offset"],
        "noise_std_mps": {"noise-000": 0, "noise-008": .08},
        "policies": policies,
        "baseline_policy": "k4-ema80",
        "holdout_noise": "noise-008",
        "holdout_dropouts": ["permanent", "burst", "none"],
        "coast_by_observer": {"ema": "ema-coast", "impulse": "impulse-coast"},
        "stage": {
            "ema_tau_s": .08, "model_mass_kg": 1, "enter_speed_mps": .08, "enter_ticks": 3,
            "exit_speed_mps": .12, "exit_ticks": 2, "low_velocity_gain": 4,
            "hold_position_gain": 8, "low_force_limit_n": .6,
        },
        "evaluation": previous["evaluation"],
    }
    for field, value in expected.items():
        if protocol.get(field) != value:
            raise ValueError(f"Frozen protocol mismatch: {field}")
    candidates = protocol.get("candidate_policies", [])
    expected_candidates = {name for name, policy in policies.items() if policy["mode"] in ("staged", "hold")}
    if len(candidates) != len(expected_candidates) or set(candidates) != expected_candidates:
        raise ValueError("Frozen candidate policies must be the four staged or holding policies")
    old_control = previous["policies"][protocol["baseline_policy"]]
    if (previous["baseline_protocol_sha256"] != prior_sha
            or old_control != {"kd": 4, "ema_tau_s": .08}
            or prior["mass"] != protocol["stage"]["model_mass_kg"]):
        raise ValueError("Prior protocols disagree with the sustained baseline or fixed plant mass")


def phase_cases(args, protocol, protocol_sha):
    selection_raw = None
    if args.phase == "matrix":
        if args.selection is not None:
            raise ValueError("Matrix phase takes no selection")
        combinations = itertools.product(
            ["permanent"], protocol["noise_std_mps"], protocol["policies"], protocol["development_seeds"],
        )
    else:
        if args.selection is None:
            raise ValueError("Holdout phase requires --selection")
        selection_raw = args.selection.read_bytes()
        selection = json.loads(selection_raw)
        candidate = selection["candidate"]
        if (selection["protocolSha256"] != protocol_sha
                or not re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
                or candidate not in protocol["candidate_policies"]):
            raise ValueError("Holdout selection must name an allowed policy and its frozen matrix audit")
        coast = protocol["coast_by_observer"][protocol["policies"][candidate]["observer"]]
        if selection["coastPolicy"] != coast:
            raise ValueError("The holdout coast policy must use the candidate's observer")
        noise = protocol["holdout_noise"]
        seeds = protocol["holdout_seeds"]
        combinations = itertools.chain(
            itertools.product(protocol["holdout_dropouts"], [noise], [protocol["baseline_policy"], candidate], seeds),
            itertools.product(["permanent"], [noise], [coast], seeds),
        )
    return [
        {"file": f"{dropout}__{noise}__{policy}__{seed}.csv.gz", "dropout": dropout,
         "noise": noise, "policy": policy, "seed": seed}
        for dropout, noise, policy, seed in combinations
    ], selection_raw


class VelocityObserver:
    """Estimate velocity from local samples and previously issued force commands."""

    def __init__(self, kind, period, settings):
        self.kind = kind
        self.alpha = -math.expm1(-period / settings["ema_tau_s"])
        self.impulse_scale = period / settings["model_mass_kg"]
        self.ema = None
        self.impulse = np.zeros(2)
        self.residual_mean = np.zeros(2)
        self.samples = 0

    def update(self, measurement, previous_force):
        if self.kind == "ema":
            if self.ema is None:
                self.ema = measurement.copy()
            else:
                self.ema += self.alpha * (measurement - self.ema)
            return self.ema

        self.impulse += previous_force * self.impulse_scale
        self.samples += 1
        residual = measurement - self.impulse
        self.residual_mean += (residual - self.residual_mean) / self.samples
        return self.impulse + self.residual_mean


class StagedBrake:
    def __init__(self, policy, period, full_limit, settings):
        self.low_stage = LOW_STAGES.get(policy["mode"])
        self.brake_gain = policy["brake_gain"]
        self.period = period
        self.full_limit = full_limit
        self.settings = settings
        self.reset()

    def reset(self):
        self.enter_count = 0
        self.exit_count = 0
        self.relative_position = None
        self.previous_velocity = None

    def update(self, velocity):
        settings = self.settings
        if self.low_stage is not None:
            speed = math.hypot(*velocity)
            if self.relative_position is None:
                self.enter_count = self.enter_count + 1 if speed <= settings["enter_speed_mps"] else 0
                if self.enter_count == settings["enter_ticks"]:
                    self.enter_count = 0
                    self.relative_position = np.zeros(2)
            else:
                self.exit_count = self.exit_count + 1 if speed >= settings["exit_speed_mps"] else 0
                if self.exit_count == settings["exit_ticks"]:
                    self.reset()
                else:
                    # Dead-reckon relative displacement from the velocity estimate inside the low-speed mode.
                    self.relative_position += (self.previous_velocity + velocity) * (self.period / 2)

        relative = self.relative_position
        if relative is None:
            force = np.clip(-self.brake_gain * velocity, -self.full_limit, self.full_limit)
            return force, 1, None

        self.previous_velocity = velocity.copy()
        if self.low_stage == 3:
            return np.zeros(2), 3, relative
        effort = -settings["low_velocity_gain"] * velocity
        if self.low_stage == 4:
            effort -= settings["hold_position_gain"] * relative
        limit = settings["low_force_limit_n"]
        return np.clip(effort, -limit, limit), self.low_stage, relative


def episode(p, repo, control, protocol, case, target):
    model = mujoco.MjModel.from_xml_path(str(repo / baseline.STUDY / "scene.xml"))
    dt, period, limit = p["timestep"], p["control_period"], p["force_limit"]
    model.opt.timestep = dt
    model.actuator_ctrlrange[:] = [-limit, limit]
    data = mujoco.MjData(model)
    mover = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "mover")
    model.body_mass[mover] *= p["mass"]
    model.body_inertia[mover] *= p["mass"]
    mujoco.mj_setConst(model, data)
    mujoco.mj_forward(model, data)

    control_steps = round(period / dt)
    delay = round(p["delay"] / dt)
    steps = round(p["duration"] / dt)
    goal = np.asarray(p["goal"])
    seed, dropout = case["seed"], case["dropout"]
    policy = protocol["policies"][case["policy"]]
    settings = protocol["stage"]
    observer = VelocityObserver(policy["observer"], period, settings)
    brake = StagedBrake(policy, period, limit, settings)
    profile = {"delay_ms": [0], "max_age_ms": 0, "drop_ms": [], "noise_mps": protocol["noise_std_mps"][case["noise"]]}
    local = robustness.LocalVelocityChannel(profile, protocol["local_noise_seed_offset"] + seed, round(1000 * period))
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
                is_control = tick % control_steps == 0
                local_fields = (None,) * 10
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

                    # The observer reads the local sensor, plus force that has already been issued.
                    now_ms, sent_delay, latest = local.update(tick // control_steps, data.qvel[:2])
                    if latest is None or latest[0] != now_ms:
                        raise ValueError("The protocol requires a zero-delay local sample at each control tick")
                    measurement = latest[1]
                    filtered = observer.update(measurement, force)
                    relative = None
                    if stale:
                        force, stage, relative = brake.update(filtered)
                    else:
                        stage = 0
                        brake.reset()
                        if observed is not None:
                            force = control.command(
                                goal, observed, estimated, params["kp"], params["kd"],
                                t - capture, "hold", limit, p["fresh_limit"], p["fade_end"],
                            )
                    use_local = stage not in (0, 3)
                    local_fields = (
                        sent_delay, latest[0] / 1000, *measurement, int(use_local), *filtered, stage,
                        *(relative if relative is not None else (None, None)),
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
    parser.add_argument("--phase", choices=("matrix", "holdout"), required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()

    prior_raw = (HERE / "protocol.json").read_bytes()
    previous_raw = (HERE / sustained.PROTOCOL_NAME).read_bytes()
    protocol_raw = (HERE / PROTOCOL_NAME).read_bytes()
    prior, previous, protocol = (json.loads(raw) for raw in (prior_raw, previous_raw, protocol_raw))
    prior_sha, previous_sha, protocol_sha = (baseline.sha256(raw) for raw in (prior_raw, previous_raw, protocol_raw))
    check_protocol(protocol, prior, previous, prior_sha, previous_sha)
    repo = args.repo.resolve()
    control, upstream = baseline.load_upstream(repo)
    baseline.validate_protocol(prior, repo)
    cases, selection = phase_cases(args, protocol, protocol_sha)

    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    (output / PROTOCOL_NAME).write_bytes(protocol_raw)
    hashes = {PROTOCOL_NAME: protocol_sha}
    if selection is not None:
        (output / "selection.json").write_bytes(selection)
        hashes["selection.json"] = baseline.sha256(selection)
    steps = 0
    for case in cases:
        target = output / case["file"]
        steps += episode(prior, repo, control, protocol, case, target)
        hashes[target.name] = baseline.sha256(target.read_bytes())
    manifest = {
        "version": protocol["version"],
        "phase": args.phase,
        "protocol_sha256": protocol_sha,
        "baseline_protocol_sha256": prior_sha,
        "sustained_protocol_sha256": previous_sha,
        "runner_sha256": baseline.sha256(Path(__file__).read_bytes()),
        "upstream_commit": baseline.UPSTREAM_COMMIT,
        "physical_steps": steps,
        "trials": cases,
        "files_sha256": hashes,
        "environment": {
            "python": platform.python_version(), "mujoco": mujoco.__version__,
            "numpy": np.__version__, "platform": platform.platform(),
            "upstream_files_sha256_lf": upstream,
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{args.phase}: {len(cases)} trials, {steps} physical steps")


if __name__ == "__main__":
    main()
