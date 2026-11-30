"""Run the frozen sustained-braking mechanism, development, or holdout experiment."""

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


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "sustained_protocol.json"
COLUMNS = (*robustness.COLUMNS, "filtered_vx", "filtered_vy")


def check_protocol(protocol, prior, previous, prior_sha, previous_sha):
    policies = {
        f"k{kd}-{name}": {"kd": kd, "ema_tau_s": tau}
        for kd in (8, 4)
        for name, tau in (("raw", 0), ("ema40", .04), ("ema80", .08))
    }
    expected = {
        "version": 1,
        "baseline_protocol_sha256": prior_sha,
        "robustness_protocol_sha256": previous_sha,
        "development_seeds": previous["seeds"],
        "holdout_seeds": list(range(1000, 1060)),
        "local_noise_seed_offset": previous["local_noise_seed_offset"],
        "noise_std_mps": {"noise-000": 0, "noise-002": .02, "noise-004": .04, "noise-008": .08},
        "policies": policies,
        "baseline_policy": "k8-raw",
        "holdout_noise": "noise-008",
        "mechanism_arms": ["continue-noise", "remove-noise", "zero-force"],
        "holdout_dropouts": ["permanent", "burst", "none"],
        "evaluation": {
            "confirmation_deadline_s": 1.2, "post_window_s": 2, "alternative_hold_s": .6,
            "stop_distance_p95_m": .15, "post_travel_p95_m": .05,
        },
    }
    for field, value in expected.items():
        if protocol.get(field) != value:
            raise ValueError(f"Frozen protocol mismatch: {field}")
    if prior["braking_gain"] != policies["k8-raw"]["kd"] or previous["baseline_protocol_sha256"] != prior_sha:
        raise ValueError("Historical protocols disagree with the frozen baseline")


def branch_indices(prior, protocol, previous_audit, previous_runner_sha):
    standard_audit = (
        previous_audit.get("baselineProtocolSha256") == protocol["baseline_protocol_sha256"]
        and previous_audit.get("protocolSha256") == protocol["robustness_protocol_sha256"]
        and previous_audit.get("runnerSha256") == previous_runner_sha
    )
    blog_commit = previous_audit.get("blogCommit", "")
    reproduction_ledger = (
        previous_audit.get("reportSha256") == protocol["published_robustness_report_sha256"]
        and previous_audit.get("companionCommit") == baseline.UPSTREAM_COMMIT
        and len(blog_commit) >= 7 and protocol["published_release"].startswith(blog_commit)
        and previous_audit.get("runsByteIdentical") is True
    )
    if not (standard_audit or reproduction_ledger):
        raise ValueError("Baseline audit provenance disagrees with the historical experiment")
    dt = prior["timestep"]
    period = round(prior["control_period"] / dt)
    steps = round(prior["duration"] / dt)
    result = {}
    for item in previous_audit["cases"]:
        if item["dropout"] != "permanent" or item["profile"] != "noise-008":
            continue
        seed = item["seed"]
        confirmation = item["confirmedAfterTriggerS"]
        if seed in result or confirmation is None or item["resumeControlS"] is not None:
            raise ValueError(f"Expected one confirmed permanent-loss baseline for seed {seed}")
        trigger = item["firstStaleControlS"]
        if trigger is None or not math.isfinite(trigger) or not math.isfinite(confirmation) or confirmation <= 0:
            raise ValueError(f"Invalid confirmation time for seed {seed}")
        absolute = trigger + confirmation
        state_index = round(absolute / dt)
        if not math.isclose(state_index * dt, absolute, rel_tol=0, abs_tol=baseline.TIME_TOLERANCE):
            raise ValueError(f"Baseline confirmation is off the physics clock for seed {seed}")
        # This integer is strictly after the state that completed the confirmation window.
        index = state_index // period + 1
        if not 0 < index * period < steps:
            raise ValueError(f"Baseline confirmation leaves no control tick for seed {seed}")
        result[seed] = index
    if set(result) != set(protocol["development_seeds"]):
        raise ValueError("Baseline audit is missing a frozen development seed")
    return result


def phase_cases(args, prior, protocol, protocol_sha, previous_runner_sha):
    snapshots = {}
    branches = {}
    if args.phase == "mechanism":
        if args.baseline_audit is None or args.selection is not None:
            raise ValueError("Mechanism phase requires --baseline-audit")
        snapshots["baseline-audit.json"] = args.baseline_audit.read_bytes()
        branches = branch_indices(prior, protocol, json.loads(snapshots["baseline-audit.json"]), previous_runner_sha)
        combinations = itertools.product(
            ["permanent"], ["noise-008"], [protocol["baseline_policy"]],
            protocol["mechanism_arms"], protocol["development_seeds"],
        )
    elif args.phase == "matrix":
        if args.baseline_audit is not None or args.selection is not None:
            raise ValueError("Matrix phase takes no stage inputs")
        combinations = itertools.product(
            ["permanent"], protocol["noise_std_mps"], protocol["policies"], ["control"],
            protocol["development_seeds"],
        )
    else:
        if args.selection is None or args.baseline_audit is not None:
            raise ValueError("Holdout phase requires --selection")
        snapshots["selection.json"] = args.selection.read_bytes()
        selection = json.loads(snapshots["selection.json"])
        candidate = selection["candidate"]
        if (
            selection["protocolSha256"] != protocol_sha
            or not re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
            or candidate not in protocol["policies"]
            or candidate == protocol["baseline_policy"]
        ):
            raise ValueError("Holdout selection must name a distinct policy and its frozen matrix audit")
        combinations = itertools.product(
            protocol["holdout_dropouts"], [protocol["holdout_noise"]],
            [protocol["baseline_policy"], candidate], ["control"], protocol["holdout_seeds"],
        )

    cases = []
    for dropout, noise, policy, arm, seed in combinations:
        cases.append({
            "file": f"{dropout}__{noise}__{policy}__{arm}__{seed}.csv.gz",
            "dropout": dropout,
            "noise": noise,
            "policy": policy,
            "arm": arm,
            "seed": seed,
            "branch_control_index": branches.get(seed),
        })
    return cases, snapshots


def episode(p, repo, control, protocol, case, target):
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
    profile = {
        "delay_ms": [0], "max_age_ms": 0, "drop_ms": [],
        "noise_mps": protocol["noise_std_mps"][case["noise"]],
    }
    seed = case["seed"]
    dropout = case["dropout"]
    arm = case["arm"]
    branch = case["branch_control_index"]
    policy = protocol["policies"][case["policy"]]
    tau = policy["ema_tau_s"]
    alpha = -math.expm1(-p["control_period"] / tau) if tau else 1.0
    local = robustness.LocalVelocityChannel(
        profile, protocol["local_noise_seed_offset"] + seed, round(1000 * p["control_period"]),
    )
    noise = np.random.default_rng(seed)
    positions = deque()
    params = p["parameters"]
    estimator = control.Estimator(params["tau"])
    observed, capture, estimated = None, -1.0, np.zeros(2)
    force = np.zeros(2)
    filtered = None
    stale = False

    with target.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            for tick in range(steps):
                t = tick * dt
                is_control = tick % period == 0
                local_fields = (None,) * 7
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

                    index = tick // period
                    if index == branch and arm == "remove-noise":
                        # The adapter still consumes the same random draws from this tick onward.
                        profile["noise_mps"] = 0
                    now_ms, sent_delay, latest = local.update(index, data.qvel[:2])
                    current = latest is not None and now_ms - latest[0] <= profile["max_age_ms"]
                    if not current:
                        raise ValueError("The protocol requires a zero-delay local sample at each control tick")
                    measurement = latest[1]
                    # Warm up on all fresh local samples, including while the position loop is active.
                    if filtered is None or not tau:
                        filtered = measurement.copy()
                    else:
                        filtered += alpha * (measurement - filtered)
                    bypass = arm == "zero-force" and index >= branch
                    use_local = stale and not bypass
                    local_fields = (sent_delay, latest[0] / 1000, *measurement, int(use_local), *filtered)
                    if stale:
                        force = np.clip(-policy["kd"] * filtered, -limit, limit) if use_local else np.zeros(2)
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
    parser.add_argument("--phase", choices=("mechanism", "matrix", "holdout"), required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline-audit", type=Path)
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()

    prior_raw = (HERE / "protocol.json").read_bytes()
    previous_raw = (HERE / robustness.PROTOCOL_NAME).read_bytes()
    protocol_raw = (HERE / PROTOCOL_NAME).read_bytes()
    prior, previous, protocol = (json.loads(raw) for raw in (prior_raw, previous_raw, protocol_raw))
    prior_sha, previous_sha, protocol_sha = (baseline.sha256(raw) for raw in (prior_raw, previous_raw, protocol_raw))
    previous_runner_sha = baseline.sha256(Path(robustness.__file__).read_bytes())
    check_protocol(protocol, prior, previous, prior_sha, previous_sha)
    repo = args.repo.resolve()
    control, upstream = baseline.load_upstream(repo)
    baseline.validate_protocol(prior, repo)
    cases, snapshots = phase_cases(args, prior, protocol, protocol_sha, previous_runner_sha)

    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    snapshots[PROTOCOL_NAME] = protocol_raw
    hashes = {}
    for name, content in snapshots.items():
        (output / name).write_bytes(content)
        hashes[name] = baseline.sha256(content)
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
        "robustness_protocol_sha256": previous_sha,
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
