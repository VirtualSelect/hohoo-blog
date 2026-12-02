"""Run the frozen handoff and plant-mismatch experiments."""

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
import run_guarded as guarded
import run_robustness as robustness
import run_staged as staged


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "recovery_protocol.json"
PHASES = ("matrix", "equivalence", "pressure", "window", "holdout")
COLUMNS = (*guarded.COLUMNS, "actual_fx_n", "actual_fy_n", "recovery_local_damping")


def check_protocol(protocol, previous, hashes):
    policies = {"impulse-hold": {"guarded": False, "hold_kd": 4, "handoff": "pd", "window": 0}}
    policies.update({
        f"guard-k{gain}-{handoff}{suffix}": {"guarded": True, "hold_kd": gain, "handoff": handoff, "window": window}
        for gain in (4, 6) for handoff in ("pd", "local") for suffix, window in (("", 0), ("-w40", 40))
    })
    expected = {
        **hashes,
        "version": 1,
        "plant_cases": {
            "nominal": {"mass": 1, "eta": 1},
            "mass-up": {"mass": 1.10, "eta": 1},
            "force-down": {"mass": 1, "eta": 0.9090909090909091},
            "matched-ratio": {"mass": .90, "eta": .90},
            "mass-down": {"mass": .90, "eta": 1},
        },
        "policies": policies,
        "noise_std_mps": previous["noise_std_mps"],
        "local_noise_seed_offset": previous["local_noise_seed_offset"],
        "evaluation": previous["evaluation"],
    }
    for key, value in expected.items():
        if protocol.get(key) != value:
            raise ValueError(f"Frozen protocol mismatch: {key}")
    seeds = protocol["seed_sets"]
    if (seeds["equivalence"] != [3009, 3018, 3031, 3058]
            or seeds["holdout"] != list(range(4000, 4060))
            or len(seeds["dev"]) != 20
            or len(set(seeds["dev"])) != 20
            or set(seeds["dev"]) & set(seeds["holdout"])):
        raise ValueError("Frozen seed sets are incomplete or overlap the holdout")
    if set(protocol["phase_table"]) != set(PHASES):
        raise ValueError("The recovery plan must describe every phase")


def phase_cases(args, protocol, protocol_sha):
    selection_raw = None
    candidate = None
    if args.phase == "holdout":
        if args.selection is None:
            raise ValueError("Holdout phase requires --selection")
        selection_raw = args.selection.read_bytes()
        selection = json.loads(selection_raw)
        candidate = selection["candidate"]
        if (selection["protocolSha256"] != protocol_sha
                or not re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
                or candidate not in protocol["selection"]["candidate_policies"]):
            raise ValueError("Holdout selection must name an eligible policy and its frozen development audit")
    elif args.selection is not None:
        raise ValueError("Only the holdout phase uses a selection")

    cases = []
    names = set()
    for row in protocol["phase_table"][args.phase]:
        noise = row["noise"]
        if noise not in protocol["noise_std_mps"]:
            raise ValueError(f"Unknown local velocity noise: {noise}")
        policies = [candidate if policy == "@candidate" else policy for policy in row["policies"]]
        combinations = itertools.product(row["plants"], row["dropouts"], policies, protocol["seed_sets"][row["seeds"]])
        for plant, dropout, policy, seed in combinations:
            if (plant not in protocol["plant_cases"] or dropout not in ("none", "burst", "permanent")
                    or policy not in protocol["policies"] or type(seed) is not int or seed < 0):
                raise ValueError(f"Invalid trial: {plant}, {dropout}, {policy}, {seed}")
            name = f"{plant}__{dropout}__{noise}__{policy}__{seed}.csv.gz"
            if name in names:
                raise ValueError(f"Duplicate trial: {name}")
            names.add(name)
            cases.append({"file": name, "plant": plant, "dropout": dropout, "noise": noise, "policy": policy, "seed": seed})
    if not cases:
        raise ValueError(f"No trials defined for {args.phase}")
    return cases, selection_raw


class WindowVelocityObserver:
    """Retain recent sensor residuals while integrating all previously issued commands."""

    def __init__(self, period, model_mass, window):
        self.impulse_scale = period / model_mass
        self.impulse = np.zeros(2)
        self.residuals = deque(maxlen=window)

    @property
    def samples(self):
        return len(self.residuals)

    def update(self, measurement, previous_command):
        self.impulse += previous_command * self.impulse_scale
        self.residuals.append(measurement - self.impulse)
        residual_mean = [math.fsum(axis) / self.samples for axis in zip(*self.residuals)]
        return self.impulse + residual_mean


def low_speed_command(estimate, relative, policy, position_policy, settings, taper, sigma, samples, original_force):
    force, fields = guarded.position_guard(estimate, relative, position_policy, settings, taper, sigma, samples)
    if not policy["guarded"]:
        return original_force, fields
    if policy["hold_kd"] != settings["low_velocity_gain"]:
        # The spring cap is computed above from the original damping gain. Only this term changes.
        damping = -policy["hold_kd"] * estimate
        limit = settings["low_force_limit_n"]
        force = np.clip(damping + fields[:2], -limit, limit)
    return force, fields


def episode(p, repo, control, previous_stage, previous_guard, protocol, case, target):
    model = mujoco.MjModel.from_xml_path(str(repo / baseline.STUDY / "scene.xml"))
    dt, period, limit = p["timestep"], p["control_period"], p["force_limit"]
    model.opt.timestep = dt
    model.actuator_ctrlrange[:] = [-limit, limit]
    plant = protocol["plant_cases"][case["plant"]]
    # The actuator transmits eta times the limited command. The observer never receives this value.
    model.actuator_gear[:, 0] *= plant["eta"]
    data = mujoco.MjData(model)
    mover = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "mover")
    model.body_mass[mover] *= plant["mass"]
    model.body_inertia[mover] *= plant["mass"]
    mujoco.mj_setConst(model, data)
    mujoco.mj_forward(model, data)

    control_steps = round(period / dt)
    delay = round(p["delay"] / dt)
    steps = round(p["duration"] / dt)
    goal = np.asarray(p["goal"])
    seed, dropout = case["seed"], case["dropout"]
    policy = protocol["policies"][case["policy"]]
    base_policy = previous_stage["policies"]["impulse-hold"]
    position_policy = previous_guard["policies"]["relative-margin" if policy["guarded"] else "impulse-hold"]
    taper = previous_guard["taper"]
    settings = previous_stage["stage"]
    if policy["window"]:
        observer = WindowVelocityObserver(period, settings["model_mass_kg"], policy["window"])
    else:
        observer = staged.VelocityObserver(base_policy["observer"], period, settings)
    brake = staged.StagedBrake(base_policy, period, limit, settings)
    sigma = protocol["noise_std_mps"][case["noise"]]
    profile = {"delay_ms": [0], "max_age_ms": 0, "drop_ms": [], "noise_mps": sigma}
    local = robustness.LocalVelocityChannel(profile, protocol["local_noise_seed_offset"] + seed, round(1000 * period))
    noise = np.random.default_rng(seed)
    positions = deque()
    params = p["parameters"]
    estimator = control.Estimator(params["tau"])
    observed, capture, estimated = None, -1.0, np.zeros(2)
    command = np.zeros(2)
    stale = False

    with target.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            for tick in range(steps):
                t = tick * dt
                is_control = tick % control_steps == 0
                local_fields = (None,) * 10
                guard_fields = (None,) * 5
                local_handoff = None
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
                    was_stale = stale
                    stale = observed is not None and t - capture > p["fresh_limit"] + baseline.TIME_TOLERANCE

                    now_ms, sent_delay, latest = local.update(tick // control_steps, data.qvel[:2])
                    if latest is None or latest[0] != now_ms:
                        raise ValueError("The protocol requires a zero-delay local sample at each control tick")
                    measurement = latest[1]
                    filtered = observer.update(measurement, command)
                    relative = None
                    local_handoff = int(was_stale and not stale and policy["handoff"] == "local")
                    if stale:
                        command, stage, relative = brake.update(filtered)
                        if stage == 4:
                            command, guard_fields = low_speed_command(
                                filtered, relative, policy, position_policy, settings, taper, sigma,
                                observer.samples, command,
                            )
                    else:
                        stage = 0
                        brake.reset()
                        if observed is not None:
                            damping_velocity = filtered if local_handoff else estimated
                            command = control.command(
                                goal, observed, damping_velocity, params["kp"], params["kd"],
                                t - capture, "hold", limit, p["fresh_limit"], p["fade_end"],
                            )
                    use_local = stage not in (0, 3)
                    local_fields = (
                        sent_delay, latest[0] / 1000, *measurement, int(use_local), *filtered, stage,
                        *(relative if relative is not None else (None, None)),
                    )
                data.ctrl[:] = command
                mujoco.mj_step(model, data)
                writer.writerow((
                    (tick + 1) * dt, *data.qpos[:2], *data.qvel[:2], *command, int(is_control),
                    capture, *(observed if observed is not None else (0, 0)), *estimated, int(stale),
                    *local_fields, *guard_fields, *data.qfrc_actuator[:2], local_handoff,
                ))
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=PHASES, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()

    prior_raw = (HERE / "protocol.json").read_bytes()
    stage_raw = (HERE / staged.PROTOCOL_NAME).read_bytes()
    guard_raw = (HERE / guarded.PROTOCOL_NAME).read_bytes()
    protocol_raw = (HERE / PROTOCOL_NAME).read_bytes()
    prior, stage, guard, protocol = (json.loads(raw) for raw in (prior_raw, stage_raw, guard_raw, protocol_raw))
    hashes = {
        "baseline_protocol_sha256": baseline.sha256(prior_raw),
        "staged_protocol_sha256": baseline.sha256(stage_raw),
        "guarded_protocol_sha256": baseline.sha256(guard_raw),
    }
    protocol_sha = baseline.sha256(protocol_raw)
    guarded.check_protocol(guard, stage, hashes["baseline_protocol_sha256"], hashes["staged_protocol_sha256"])
    if stage["stage"]["model_mass_kg"] != 1 or stage["stage"]["low_velocity_gain"] != 4:
        raise ValueError("The observer and position cap must retain their original mass and damping gain")
    check_protocol(protocol, guard, hashes)
    repo = args.repo.resolve()
    control, upstream = baseline.load_upstream(repo)
    baseline.validate_protocol(prior, repo)
    cases, selection = phase_cases(args, protocol, protocol_sha)

    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    (output / PROTOCOL_NAME).write_bytes(protocol_raw)
    files = {PROTOCOL_NAME: protocol_sha}
    if selection is not None:
        (output / "selection.json").write_bytes(selection)
        files["selection.json"] = baseline.sha256(selection)
    steps = 0
    for case in cases:
        target = output / case["file"]
        steps += episode(prior, repo, control, stage, guard, protocol, case, target)
        files[target.name] = baseline.sha256(target.read_bytes())
    manifest = {
        "version": protocol["version"],
        "phase": args.phase,
        "protocol_sha256": protocol_sha,
        **hashes,
        "runner_sha256": baseline.sha256(Path(__file__).read_bytes()),
        "upstream_commit": baseline.UPSTREAM_COMMIT,
        "physical_steps": steps,
        "trials": cases,
        "files_sha256": files,
        "environment": {
            "python": platform.python_version(), "mujoco": mujoco.__version__, "numpy": np.__version__,
            "platform": platform.platform(), "upstream_files_sha256_lf": upstream,
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{args.phase}: {len(cases)} trials, {steps} physical steps")


if __name__ == "__main__":
    main()
