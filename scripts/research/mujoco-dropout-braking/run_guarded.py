"""Compare position-force guards on the pinned impulse-compensated brake."""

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
import run_staged as staged


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "guarded_protocol.json"
COLUMNS = (
    *staged.COLUMNS, "position_force_x_n", "position_force_y_n", "position_cap_scale",
    "position_taper_scale", "guarded_speed_mps",
)


def check_protocol(protocol, previous, prior_sha, previous_sha):
    expected = {
        "version": 1,
        "baseline_protocol_sha256": prior_sha,
        "staged_protocol_sha256": previous_sha,
        "development_seeds": [*previous["development_seeds"], 2017],
        "holdout_seeds": list(range(3000, 3060)),
        "local_noise_seed_offset": previous["local_noise_seed_offset"],
        "noise_std_mps": previous["noise_std_mps"],
        "baseline_policy": "impulse-hold",
        "holdout_noise": "noise-008",
        "holdout_dropouts": ["permanent", "burst", "none"],
        "taper": {"start_mps": .020, "stop_mps": .040, "margin_multiplier": 2.45},
        "evaluation": previous["evaluation"],
    }
    for field, expected_value in expected.items():
        if protocol.get(field) != expected_value:
            raise ValueError(f"Frozen protocol mismatch: {field}")
    if (previous["baseline_protocol_sha256"] != prior_sha
            or previous["policies"]["impulse-hold"] != {"observer": "impulse", "mode": "hold", "brake_gain": 10}):
        raise ValueError("The prior staged protocol does not provide the frozen control")

    policies = protocol["policies"]
    controls = {
        "impulse-hold": {"cap_n": None, "damping_ratio": None, "taper": "none"},
        "velocity-only": {"cap_n": 0, "damping_ratio": None, "taper": "none"},
    }
    if any(policies.get(name) != policy for name, policy in controls.items()):
        raise ValueError("Impulse-hold and velocity-only controls must match the frozen protocol")
    candidates = protocol["candidate_policies"]
    if len(candidates) != 8 or set(candidates) != policies.keys() - controls.keys():
        raise ValueError("Select from the eight guarded policies")
    if len(set(candidates)) != len(candidates):
        raise ValueError("Candidate policies must be unique")
    guards = set()
    for name in candidates:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError(f"Invalid candidate policy ID: {name}")
        policy = policies[name]
        if (policy.keys() != {"cap_n", "damping_ratio", "taper"}
                or policy["cap_n"] not in (None, .025, .04)
                or policy["damping_ratio"] not in (None, .5)
                or policy["taper"] not in ("none", "estimate", "margin")):
            raise ValueError(f"Invalid candidate position guard: {name}")
        guards.add((policy["cap_n"], policy["damping_ratio"], policy["taper"]))
    if len(guards) != len(candidates) or (None, None, "none") in guards:
        raise ValueError("Candidate position guards must be distinct from one another and the control")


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
        combinations = itertools.product(
            protocol["holdout_dropouts"], [protocol["holdout_noise"]],
            [protocol["baseline_policy"], candidate], protocol["holdout_seeds"],
        )
    return [
        {"file": f"{dropout}__{noise}__{policy}__{seed}.csv.gz", "dropout": dropout,
         "noise": noise, "policy": policy, "seed": seed}
        for dropout, noise, policy, seed in combinations
    ], selection_raw


def position_guard(velocity, relative, policy, stage_rule, taper_rule, sigma, samples):
    damping = -stage_rule["low_velocity_gain"] * velocity
    position = -stage_rule["hold_position_gain"] * relative
    norm = math.hypot(*position)
    cap = policy["cap_n"] if policy["cap_n"] is not None else math.inf
    if policy["damping_ratio"] is not None:
        cap = min(cap, policy["damping_ratio"] * math.hypot(*damping))
    cap_scale = min(1.0, cap / norm) if norm else 1.0

    guarded_speed = math.hypot(*velocity)
    if policy["taper"] == "margin":
        # The compensated observer includes local measurements from the first control tick onward.
        guarded_speed += taper_rule["margin_multiplier"] * sigma / math.sqrt(samples)
    if policy["taper"] == "none":
        taper_scale = 1.0
    else:
        start, stop = taper_rule["start_mps"], taper_rule["stop_mps"]
        taper_scale = min(1.0, max(0.0, (stop - guarded_speed) / (stop - start)))
    position = position * cap_scale * taper_scale
    limit = stage_rule["low_force_limit_n"]
    force = np.clip(damping + position, -limit, limit)
    # The logged position term is measured before the final per-axis command saturation.
    return force, (*position, cap_scale, taper_scale, guarded_speed)


def episode(p, repo, control, previous, protocol, case, target):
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
    base_policy = previous["policies"][protocol["baseline_policy"]]
    settings = previous["stage"]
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
                guard_fields = (None,) * 5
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

                    now_ms, sent_delay, latest = local.update(tick // control_steps, data.qvel[:2])
                    if latest is None or latest[0] != now_ms:
                        raise ValueError("The protocol requires a zero-delay local sample at each control tick")
                    measurement = latest[1]
                    filtered = observer.update(measurement, force)
                    relative = None
                    if stale:
                        force, stage, relative = brake.update(filtered)
                        if stage == 4:
                            guarded_force, guard_fields = position_guard(
                                filtered, relative, policy, settings, protocol["taper"], sigma, observer.samples,
                            )
                            if case["policy"] != protocol["baseline_policy"]:
                                force = guarded_force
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
                    *local_fields, *guard_fields,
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
    previous_raw = (HERE / staged.PROTOCOL_NAME).read_bytes()
    protocol_raw = (HERE / PROTOCOL_NAME).read_bytes()
    prior, previous, protocol = (json.loads(raw) for raw in (prior_raw, previous_raw, protocol_raw))
    prior_sha, previous_sha, protocol_sha = (baseline.sha256(raw) for raw in (prior_raw, previous_raw, protocol_raw))
    check_protocol(protocol, previous, prior_sha, previous_sha)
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
        steps += episode(prior, repo, control, previous, protocol, case, target)
        hashes[target.name] = baseline.sha256(target.read_bytes())
    manifest = {
        "version": protocol["version"],
        "phase": args.phase,
        "protocol_sha256": protocol_sha,
        "baseline_protocol_sha256": prior_sha,
        "staged_protocol_sha256": previous_sha,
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
