"""Run the ratio-gated brake with optional recovery and observer transitions."""

import csv
import gzip
import io
from collections import deque
from functools import partial

import mujoco
import numpy as np

import run_recovery as recovery
from recovery_calibration import Calibration, CalibratedObserver
from recovery_handoff import Handoff
from run_handoff_braking import COLUMNS


def episode(baseline, repo, control, staged, guarded, protocol, case, output_file):
    policy = protocol["policies"][case["policy"]]
    calibration_mode = policy["calibration"]
    impulse_weight = policy.get("impulse_weight", 0)
    if calibration_mode not in ("reset-fit", "free-fit") or (calibration_mode == "free-fit" and impulse_weight):
        raise ValueError("Fusing the command impulse requires a calibration from a reset at rest")
    higher_gain = policy.get("boost_gain", 16)
    ramp_duration = policy.get("ramp_s", 0)
    ramp_fraction = policy.get("ramp_fraction", 1)
    ratio_gate = protocol["ratio_gate"]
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
    if "initial_velocity" in plant:
        data.qvel[:2] = plant["initial_velocity"]
    mujoco.mj_forward(model, data)

    control_steps = round(period / dt)
    delay_steps = round(baseline["delay"] / dt)
    steps = round(baseline["duration"] / dt)
    goal = np.asarray(baseline["goal"])
    seed, dropout = case["seed"], case["dropout"]
    base_policy = staged["policies"]["impulse-hold"]
    position_policy = guarded["policies"]["relative-margin" if policy["guarded"] else "impulse-hold"]
    settings = staged["stage"]
    taper = guarded["taper"]
    calibration = Calibration(period, dt)
    observer = CalibratedObserver(policy["window"])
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
    ramp_anchor = None
    ramp_tick = 0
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
                        if not ratio_frozen and t - capture <= baseline["fresh_limit"] + tolerance:
                            calibration.observe(capture, observed)
                    was_stale = stale
                    stale = observed is not None and t - capture > baseline["fresh_limit"] + tolerance
                    if stale and not ratio_frozen:
                        ratio = calibration.fit(known_rest=calibration_mode == "reset-fit")
                        if ratio < ratio_gate:
                            brake.brake_gain = higher_gain
                        ratio_frozen = True

                    now_ms, sent_delay, latest = local.update(tick // control_steps, data.qvel[:2])
                    if latest is None or latest[0] != now_ms:
                        raise ValueError("The protocol requires a current local sample at each control tick")
                    measurement = latest[1]
                    filtered = observer.update(measurement, impulse, ratio)
                    if impulse_weight and ratio_frozen:
                        filtered = (1 - impulse_weight) * filtered + impulse_weight * ratio * impulse
                    relative = None
                    handoff_step, weight = 0, None
                    if stale:
                        ramp_anchor = None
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
                            if was_stale and ratio < ratio_gate and ramp_duration and ramp_fraction:
                                ramp_anchor = observed.copy()
                                ramp_tick = 0
                            target = goal
                            if ramp_anchor is not None:
                                ramp_tick += 1
                                progress = min(ramp_tick * period / ramp_duration, 1.0)
                                if progress < 1.0:
                                    target = goal - ramp_fraction * (1 - progress) * (goal - ramp_anchor)
                                else:
                                    ramp_anchor = None
                            compute = partial(control.command, target, observed, kp=params["kp"], kd=params["kd"],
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
