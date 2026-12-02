"""Run preregistered three-step handoff and plant calibration comparisons."""

import argparse
import csv
import gzip
import io
import json
import platform
from collections import deque
from functools import partial
from pathlib import Path

import mujoco
import numpy as np

import run_recovery as recovery
from recovery_calibration import Calibration, CalibratedObserver
from recovery_handoff import Handoff


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "handoff_protocol.json"
PHASES = ("handoff", "pressure", "joint", "holdout")
COLUMNS = (*recovery.COLUMNS, "handoff_step", "handoff_weight", "observer_ratio")
SOURCE_NAMES = (
    "run_handoff_braking.py", "run_recovery.py", "recovery_handoff.py", "recovery_calibration.py",
    "run.py", "run_staged.py", "run_guarded.py", "run_robustness.py",
)


def episode(baseline, repo, control, staged, guarded, protocol, case, output_file):
    model = mujoco.MjModel.from_xml_path(str(repo / recovery.baseline.STUDY / "scene.xml"))
    dt, period, limit = (baseline[key] for key in ("timestep", "control_period", "force_limit"))
    model.opt.timestep = dt
    model.actuator_ctrlrange[:] = [-limit, limit]
    plant = protocol["plant_cases"][case["plant"]]
    model.actuator_gear[:, 0] *= plant["eta"]
    data = mujoco.MjData(model)
    mover = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "mover")
    model.body_mass[mover] *= plant["mass"]
    model.body_inertia[mover] *= plant["mass"]
    mujoco.mj_setConst(model, data)
    mujoco.mj_forward(model, data)

    control_steps = round(period / dt)
    delay_steps = round(baseline["delay"] / dt)
    steps = round(baseline["duration"] / dt)
    goal = np.asarray(baseline["goal"])
    seed, dropout = case["seed"], case["dropout"]
    policy = protocol["policies"][case["policy"]]
    base_policy = staged["policies"]["impulse-hold"]
    position_policy = guarded["policies"]["relative-margin" if policy["guarded"] else "impulse-hold"]
    settings = staged["stage"]
    taper = guarded["taper"]
    calibration = None
    if policy["calibration"] != "nominal":
        calibration = Calibration(period, dt)
        observer = CalibratedObserver(policy["window"])
    elif policy["window"]:
        observer = recovery.WindowVelocityObserver(period, settings["model_mass_kg"], policy["window"])
    else:
        observer = recovery.staged.VelocityObserver(base_policy["observer"], period, settings)
    brake = recovery.staged.StagedBrake(base_policy, period, limit, settings)
    handoff = Handoff(policy["handoff"])
    sigma = protocol["noise_std_mps"][case["noise"]]
    sensor = {"delay_ms": [0], "max_age_ms": 0, "drop_ms": [], "noise_mps": sigma}
    local = recovery.robustness.LocalVelocityChannel(sensor, protocol["local_noise_seed_offset"] + seed,
                                                    round(1000 * period))
    rng = np.random.default_rng(seed)
    queued_positions = deque()
    params = baseline["parameters"]
    estimator = control.Estimator(params["tau"])
    observed, capture, estimated = None, -1.0, np.zeros(2)
    command = np.zeros(2)
    ratio = 1.0
    ratio_frozen = False
    stale = False
    tolerance = recovery.baseline.TIME_TOLERANCE

    with output_file.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            for tick in range(steps):
                t = tick * dt
                is_control = tick % control_steps == 0
                local_fields = (None,) * 10
                guard_fields = (None,) * 5
                handoff_fields = (None,) * 4
                if is_control:
                    if calibration is not None:
                        impulse = calibration.advance(command, tick // control_steps)
                    position_sample = data.qpos[:2].copy() + rng.normal(0, baseline["noise"], 2)
                    drop = dropout != "none" and t >= baseline["drop_start"] - tolerance and (
                        dropout == "permanent" or t < baseline["drop_end"] - tolerance
                    )
                    if not drop:
                        queued_positions.append((tick + delay_steps, t, position_sample))
                    while queued_positions and queued_positions[0][0] <= tick:
                        _, capture, observed = queued_positions.popleft()
                        estimated = estimator.update(capture, observed)
                        if calibration is not None and not ratio_frozen and t - capture <= baseline["fresh_limit"] + tolerance:
                            calibration.observe(capture, observed)
                    stale = observed is not None and t - capture > baseline["fresh_limit"] + tolerance
                    if calibration is not None and stale and not ratio_frozen:
                        if policy["calibration"] == "oracle":
                            ratio = plant["eta"] / plant["mass"]
                        else:
                            ratio = calibration.fit(known_rest=policy["calibration"] == "reset-fit")
                        ratio_frozen = True

                    now_ms, sent_delay, latest = local.update(tick // control_steps, data.qvel[:2])
                    if latest is None or latest[0] != now_ms:
                        raise ValueError("The protocol requires a current local sample at each control tick")
                    measurement = latest[1]
                    if calibration is None:
                        filtered = observer.update(measurement, command)
                    else:
                        filtered = observer.update(measurement, impulse, ratio)
                    relative = None
                    handoff_step, weight = 0, None
                    if stale:
                        command, stage, relative = brake.update(filtered)
                        if stage == 4:
                            command, guard_fields = recovery.low_speed_command(
                                filtered, relative, policy, position_policy, settings, taper,
                                sigma, observer.samples, command,
                            )
                        handoff.reset(command)
                    else:
                        stage = 0
                        brake.reset()
                        if observed is not None:
                            compute = partial(control.command, goal, observed, kp=params["kp"], kd=params["kd"],
                                              age=t - capture, policy="hold", limit=limit,
                                              fresh_limit=baseline["fresh_limit"], fade_end=baseline["fade_end"])
                            command, handoff_step, weight = handoff.command(estimated, filtered, compute)
                    local_fields = (
                        sent_delay, latest[0] / 1000, *measurement, int(stage != 0), *filtered, stage,
                        *(relative if relative is not None else (None, None)),
                    )
                    local_damping = int(handoff_step == 1 and policy["handoff"] == "local")
                    handoff_fields = (local_damping, handoff_step, weight, ratio)
                data.ctrl[:] = command
                mujoco.mj_step(model, data)
                writer.writerow((
                    (tick + 1) * dt, *data.qpos[:2], *data.qvel[:2], *command, int(is_control),
                    capture, *(observed if observed is not None else (0, 0)), *estimated, int(stale),
                    *local_fields, *guard_fields, *data.qfrc_actuator[:2], *handoff_fields,
                ))
    return steps


def load_protocol():
    names = ("protocol.json", "staged_protocol.json", "guarded_protocol.json", "recovery_protocol.json", PROTOCOL_NAME)
    raw = [(HERE / name).read_bytes() for name in names]
    baseline, staged, guarded, previous, protocol = (json.loads(value) for value in raw)
    sha256 = recovery.baseline.sha256
    if (protocol["version"] != 1 or protocol["recovery_protocol_sha256"] != sha256(raw[3])
            or any(protocol[key] != previous[key] for key in
                   ("evaluation", "recovery", "plant_cases", "local_noise_seed_offset"))
            or tuple(protocol["phase_table"]) != PHASES
            or protocol["seed_sets"]["holdout"] != list(range(5100, 5160))
            or (set(protocol["seed_sets"]["holdout"]) & set(protocol["seed_sets"]["dev"]))):
        raise ValueError("Unrecognized protocol or changed validation criteria")
    if any(protocol["policies"][candidate]["calibration"] == "oracle"
           for candidate in protocol["selection"]["candidate_policies"]):
        raise ValueError("True gain is diagnostic only")
    hashes = dict(zip(names, map(sha256, raw), strict=True))
    recovery.guarded.check_protocol(guarded, staged, hashes[names[0]], hashes[names[1]])
    return baseline, staged, guarded, protocol, raw[-1], hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=PHASES, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()
    baseline, staged, guarded, protocol, protocol_raw, hashes = load_protocol()
    sha256 = recovery.baseline.sha256
    repo = args.repo.resolve()
    control, upstream = recovery.baseline.load_upstream(repo)
    recovery.baseline.validate_protocol(baseline, repo)
    cases, selection = recovery.phase_cases(args, protocol, hashes[PROTOCOL_NAME])
    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    (output / PROTOCOL_NAME).write_bytes(protocol_raw)
    files = {PROTOCOL_NAME: hashes[PROTOCOL_NAME]}
    if selection is not None:
        (output / "selection.json").write_bytes(selection)
        files["selection.json"] = sha256(selection)
    steps = 0
    for case in cases:
        path = output / case["file"]
        steps += episode(baseline, repo, control, staged, guarded, protocol, case, path)
        files[path.name] = sha256(path.read_bytes())
    manifest = {
        "version": protocol["version"], "phase": args.phase, "protocol_sha256": hashes[PROTOCOL_NAME],
        "protocol_files_sha256": hashes,
        "source_files_sha256": {name: sha256((HERE / name).read_bytes()) for name in SOURCE_NAMES},
        "upstream_commit": baseline["upstream_commit"], "physical_steps": steps,
        "trials": cases, "files_sha256": files,
        "environment": {
            "python": platform.python_version(), "mujoco": mujoco.__version__, "numpy": np.__version__,
            "platform": platform.platform(), "upstream_files_sha256_lf": upstream,
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{args.phase}: {len(cases)} trials, {steps} physical steps")


if __name__ == "__main__":
    main()
