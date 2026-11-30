"""Independently audit sustained stopping in the high-noise study."""

import argparse
import itertools
import json
import math
import random
import re
from pathlib import Path

from audit import HERE, check_dynamics, metric, read_trace, require, stable
from audit_robustness import (
    BASE_COLUMNS,
    COLUMNS as ROBUSTNESS_COLUMNS,
    LOCAL_COLUMNS,
    LOCAL_SAMPLE,
    UPSTREAM_POSITION,
    UPSTREAM_VELOCITY,
    check_upstream,
    clip,
    near_vector,
    sha256,
    vector,
)


ENERGY_TOLERANCE_J = 1e-12
PROTOCOL_NAME = "sustained_protocol.json"
PUBLISHED_REPORT = HERE.parents[2] / "reports/mujoco-braking-robustness-20261129.json"
FILTER_COLUMNS = ("filtered_vx", "filtered_vy")
SENSOR_COLUMNS = (*LOCAL_COLUMNS, *FILTER_COLUMNS)
COLUMNS = (*ROBUSTNESS_COLUMNS, *FILTER_COLUMNS)


def loss_bounds(rows):
    start = next((index for index, row in enumerate(rows) if row["stale"]), None)
    if start is None:
        return None, None
    stop = next((index for index in range(start + 1, len(rows)) if not rows[index]["stale"]), len(rows))
    require(not any(row["stale"] for row in rows[stop:]), "Unexpected second loss interval")
    return start, stop


def physical_metrics(rows, baseline, start, stop):
    """Measure motion and positive kinetic-energy changes over complete physical steps."""
    if start is None:
        return {"lossPeakSpeedMps": None, "lossPathM": None, "positiveDeltaKLossSteps": 0,
                "positiveDeltaKLossJ": 0.0}
    previous = rows[start - 1] if start else dict.fromkeys(("x", "y", "vx", "vy"), 0.0)
    speeds = [math.hypot(previous["vx"], previous["vy"])]
    segments, gains = [], []
    for index in range(start, stop):
        row = rows[index]
        speeds.append(math.hypot(row["vx"], row["vy"]))
        segments.append(math.hypot(row["x"] - previous["x"], row["y"] - previous["y"]))
        delta_k = baseline["mass"] * 0.5 * math.fsum(
            (row[key] - previous[key]) * (row[key] + previous[key]) for key in ("vx", "vy")
        )
        if delta_k > ENERGY_TOLERANCE_J:
            gains.append(delta_k)
        previous = row
    return {"lossPeakSpeedMps": stable(max(speeds)), "lossPathM": stable(math.fsum(segments)),
            "positiveDeltaKLossSteps": len(gains), "positiveDeltaKLossJ": math.fsum(gains)}


def followup_metrics(rows, baseline, stopping, start, stop, followup_s):
    """Use a closed follow-up window beginning at the confirmed physical state."""
    confirmation = stopping["confirmedAfterTriggerS"]
    if confirmation is None:
        return {
            "sustainedOutcome": "not-triggered" if start is None else "not-confirmed",
            "sustainedThroughFollowup": None, "postConfirmObservedS": None,
            "followupObservedS": None, "firstReexceedAfterConfirmS": None,
            "followupPeakSpeedMps": None, "followupPathM": None,
            "reexceededHoldSpeedAfterConfirmation": None, "firstReexceedAfterTriggerS": None,
            "post2sTravelM": None, "post2sPeakSpeedMps": None, "post2sAboveThresholdS": None,
        }
    dt = baseline["timestep"]
    confirmed = start + round(confirmation / dt) - 1
    deadline = confirmed + round(followup_s / dt)
    speeds = [math.hypot(row["vx"], row["vy"]) for row in rows[confirmed:stop]]
    crossing = next((index for index, speed in enumerate(speeds[1:], confirmed + 1)
                     if speed > baseline["hold_speed_m_s"]), None)
    window_stop = min(deadline, stop - 1)
    if crossing is not None and crossing <= deadline:
        outcome, sustained = "reexceeded-within-followup", False
    elif deadline < stop:
        outcome, sustained = "sustained-through-followup", True
    else:
        outcome = "right-censored-at-recovery" if stop < len(rows) else "right-censored-at-end"
        sustained = None
    window_speeds = speeds[:window_stop - confirmed + 1]
    window_peak = stable(max(window_speeds))
    window_travel = stable(math.fsum(
        math.hypot(rows[index]["x"] - rows[index - 1]["x"],
                   rows[index]["y"] - rows[index - 1]["y"])
        for index in range(confirmed + 1, window_stop + 1)
    ))
    complete = deadline < stop
    return {
        "sustainedOutcome": outcome,
        "sustainedThroughFollowup": sustained,
        "postConfirmObservedS": stable((stop - 1 - confirmed) * dt),
        "followupObservedS": stable((window_stop - confirmed) * dt),
        "firstReexceedAfterConfirmS": stable((crossing - confirmed) * dt) if crossing is not None else None,
        "followupPeakSpeedMps": window_peak,
        "followupPathM": window_travel,
        "reexceededHoldSpeedAfterConfirmation": crossing is not None,
        "firstReexceedAfterTriggerS": stable((crossing + 1 - start) * dt) if crossing is not None else None,
        "post2sTravelM": window_travel if complete else None,
        "post2sPeakSpeedMps": window_peak if complete else None,
        "post2sAboveThresholdS": stable(dt * sum(speed > baseline["hold_speed_m_s"]
                                                for speed in window_speeds[1:])) if complete else None,
    }


def stopping_metrics(rows, baseline, dropout, start, stop, duration, evaluation):
    settings = {**baseline, "hold_duration_s": duration}
    stopping = metric(rows, settings)
    followup = followup_metrics(rows, baseline, stopping, start, stop, evaluation["post_window_s"])
    confirmation = stopping["confirmedAfterTriggerS"]
    if dropout != "permanent":
        outcome = "not-applicable"
    elif confirmation is None:
        outcome = "not-confirmed"
    elif confirmation > evaluation["confirmation_deadline_s"]:
        outcome = "late-confirmation"
    else:
        outcome = {None: "right-censored", False: "reexceeded", True: "passed"}[
            followup["sustainedThroughFollowup"]
        ]
    return {**stopping, **followup, "jointOutcome": outcome}


def check_local(rows, baseline, protocol, case):
    """Reconstruct sensor samples, filter memory and every stale-mode control update."""
    period = baseline["control_period"]
    ticks = round(period / baseline["timestep"])
    policy = protocol["policies"][case["policy"]]
    tau = policy["ema_tau_s"]
    alpha = -math.expm1(-period / tau) if tau else 1.0
    base_noise = protocol["noise_std_mps"][case["noise"]]
    noise = random.Random(protocol["local_noise_seed_offset"] + case["seed"])
    branch = case["branch_control_index"]
    filtered = None
    for index, row in enumerate(rows):
        if not row["control_tick"]:
            require(all(row[key] is None for key in SENSOR_COLUMNS), "Unexpected local values between control updates")
            continue
        tick = index // ticks
        switched = branch is not None and tick >= branch
        sigma = 0.0 if switched and case["arm"] == "remove-noise" else base_noise
        prior_velocity = vector(rows[index - 1], ("vx", "vy")) if index else (0.0, 0.0)
        measured = tuple(speed + sigma * noise.gauss(0, 1) for speed in prior_velocity)
        require(row["local_sent_delay_ms"] == 0
                and near_vector(vector(row, LOCAL_SAMPLE), (index * baseline["timestep"], *measured)),
                "Incorrect locally sampled velocity or capture time")
        if filtered is None or not tau:
            filtered = measured
        else:
            filtered = tuple(prior + alpha * (observed - prior) for prior, observed in zip(filtered, measured))
        require(near_vector(vector(row, FILTER_COLUMNS), filtered), "Incorrect filtered local velocity")
        use_local = bool(row["stale"] and not (switched and case["arm"] == "zero-force"))
        require(row["local_used"] == int(use_local), "Incorrect local velocity selection")
        if row["stale"]:
            expected = (tuple(clip(-policy["kd"] * speed, baseline["force_limit"]) for speed in filtered)
                        if use_local else (0.0, 0.0))
            require(near_vector(vector(row, ("fx", "fy")), expected), "Incorrect stale-mode force")


def mechanism_metrics(rows, baseline, start, stop, stopping, branch_control_index, followup_s):
    dt = baseline["timestep"]
    ticks = round(baseline["control_period"] / dt)
    branch = branch_control_index * ticks
    confirmation = stopping["confirmedAfterTriggerS"]
    require(confirmation is not None and start < branch < stop, "Invalid mechanism branch inside loss interval")
    confirmed = start + round(confirmation / dt) - 1
    require(confirmed < branch, "Mechanism branch precedes confirmation")
    limit = baseline["hold_speed_m_s"]
    above = [math.hypot(row["vx"], row["vy"]) > limit for row in rows[confirmed:stop]]
    first_after = next((index for index in range(branch, stop) if above[index - confirmed]), None)
    crossing_after = next((index for index in range(branch, stop)
                           if above[index - confirmed] and not above[index - confirmed - 1]), None)
    window_end = min(branch + round(followup_s / dt), stop)
    window = physical_metrics(rows, baseline, branch, window_end)
    return {
        "branchControlS": stable(branch * dt),
        "reexceededBeforeBranch": any(above[1:branch - confirmed]),
        "aboveThresholdAtBranch": above[branch - confirmed - 1],
        "firstAboveThresholdAfterBranchS": stable((first_after + 1 - branch) * dt)
        if first_after is not None else None,
        "firstUpwardCrossingAfterBranchS": stable((crossing_after + 1 - branch) * dt)
        if crossing_after is not None else None,
        "postBranchObservedS": stable((window_end - branch) * dt),
        "postBranchTravelM": window["lossPathM"],
        "postBranchPeakSpeedMps": window["lossPeakSpeedMps"],
        "postBranchPositiveDeltaKSteps": window["positiveDeltaKLossSteps"],
        "postBranchPositiveDeltaKJ": window["positiveDeltaKLossJ"],
    }


def audit_case(rows, baseline, protocol, case):
    required = (*BASE_COLUMNS, *UPSTREAM_POSITION, *UPSTREAM_VELOCITY)
    require(all(row[key] is not None for row in rows for key in required), "Missing physical or upstream value")
    physics_rows = [{**row, **dict.fromkeys(LOCAL_SAMPLE)} for row in rows]
    dropout = case["dropout"]
    residual = check_dynamics(physics_rows, baseline, dropout, "hold", baseline["fresh_limit"])
    check_upstream(rows, baseline)
    check_local(rows, baseline, protocol, case)
    start, stop = loss_bounds(rows)
    evaluation = protocol["evaluation"]
    stopping = stopping_metrics(rows, baseline, dropout, start, stop, baseline["hold_duration_s"], evaluation)
    hold060 = stopping_metrics(rows, baseline, dropout, start, stop, evaluation["alternative_hold_s"], evaluation)
    recovered = stop is not None and stop < len(rows)
    physical = physical_metrics(rows, baseline, start, stop)
    stats = {
        **stopping,
        **physical,
        "hold060": hold060,
        "recoveryBeforeSpeedMps": stopping["endOfLossSpeedMps"] if recovered else None,
        "pathBeforeResumeM": physical["lossPathM"] if recovered else None,
        "resumeForceN": [stable(rows[stop][key]) for key in ("fx", "fy")] if recovered else None,
    }
    if case["branch_control_index"] is not None:
        stats.update(mechanism_metrics(rows, baseline, start, stop, stopping, case["branch_control_index"],
                                      evaluation["post_window_s"]))
    return residual, stats


def read_snapshot(output, files, filename):
    content = (output / filename).read_bytes()
    require(files.get(filename) == sha256(content), f"Incorrect snapshot hash: {filename}")
    return json.loads(content)


def high_noise_cases(cases, seeds, noise_profile):
    high_noise = [case for case in cases if case["dropout"] == "permanent" and case["profile"] == noise_profile]
    require(len(high_noise) == len(seeds), "Unexpected number of historical high-noise traces")
    by_seed = {case["seed"]: case for case in high_noise}
    require(set(by_seed) == set(seeds), "Historical high-noise seeds differ from the frozen development set")
    return by_seed


def check_baseline_input(input_audit, protocol, baseline):
    """Require the mechanism's branch times to agree with the published, reproduced baseline."""
    report_raw = PUBLISHED_REPORT.read_bytes()
    require(sha256(report_raw) == protocol["published_robustness_report_sha256"], "Published report changed")
    report = json.loads(report_raw)["audit"]
    previous_runner = sha256((HERE / "run_robustness.py").read_bytes())
    ordinary_audit = (
        input_audit.get("baselineProtocolSha256") == protocol["baseline_protocol_sha256"]
        and input_audit.get("protocolSha256") == protocol["robustness_protocol_sha256"]
        and input_audit.get("runnerSha256") == previous_runner
    )
    published_revision = input_audit.get("blogCommit", "")
    ledger = (
        input_audit.get("reportSha256") == protocol["published_robustness_report_sha256"]
        and input_audit.get("companionCommit") == baseline["upstream_commit"]
        and len(published_revision) >= 7 and protocol["published_release"].startswith(published_revision)
        and input_audit.get("runsByteIdentical") is True
    )
    require(ordinary_audit or ledger, "Unknown baseline audit provenance")
    seeds = protocol["development_seeds"]
    expected = high_noise_cases(report["cases"], seeds, protocol["holdout_noise"])
    actual = high_noise_cases(input_audit["cases"], seeds, protocol["holdout_noise"])
    fields = ("firstStaleControlS", "resumeControlS", "confirmedAfterTriggerS", "firstReexceedAfterTriggerS", "csvSha256")
    require(all(vector(actual[seed], fields) == vector(expected[seed], fields) for seed in seeds),
            "Historical results disagree with the reproduced high-noise baseline")
    return expected


def expected_trials(output, manifest, protocol, baseline):
    phase = manifest["phase"]
    files = manifest["files_sha256"]
    snapshots = {PROTOCOL_NAME}
    historical = {}
    if phase == "mechanism":
        snapshots.add("baseline-audit.json")
        historical = check_baseline_input(read_snapshot(output, files, "baseline-audit.json"), protocol, baseline)
        combinations = itertools.product(("permanent",), (protocol["holdout_noise"],),
                                         (protocol["baseline_policy"],), protocol["mechanism_arms"],
                                         protocol["development_seeds"])
    elif phase == "matrix":
        combinations = itertools.product(("permanent",), protocol["noise_std_mps"], protocol["policies"],
                                         ("control",), protocol["development_seeds"])
    elif phase == "holdout":
        snapshots.add("selection.json")
        selection = read_snapshot(output, files, "selection.json")
        candidate = selection["candidate"]
        require(selection["protocolSha256"] == manifest["protocol_sha256"]
                and re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
                and candidate in protocol["policies"] and candidate != protocol["baseline_policy"],
                "Holdout selection has invalid provenance or candidate")
        require(selection.get("candidateParameters", protocol["policies"][candidate]) == protocol["policies"][candidate],
                "Holdout candidate parameters disagree with the protocol")
        combinations = itertools.product(protocol["holdout_dropouts"], (protocol["holdout_noise"],),
                                         (protocol["baseline_policy"], candidate), ("control",), protocol["holdout_seeds"])
    else:
        raise ValueError(f"Unknown study phase: {phase}")
    dt = baseline["timestep"]
    steps_per_control = round(baseline["control_period"] / dt)
    trials = {}
    for dropout, noise, policy, arm, seed in combinations:
        name = f"{dropout}__{noise}__{policy}__{arm}__{seed}.csv.gz"
        branch = None
        if historical:
            case = historical[seed]
            require(case["resumeControlS"] is None and case["confirmedAfterTriggerS"] is not None,
                    "Expected a confirmed, permanent baseline loss for the mechanism")
            absolute_confirmation = case["firstStaleControlS"] + case["confirmedAfterTriggerS"]
            elapsed_steps = round(absolute_confirmation / dt)
            require(abs(elapsed_steps * dt - absolute_confirmation) < 1e-9, "Baseline confirmation is off the physics clock")
            branch = elapsed_steps // steps_per_control + 1
        trials[name] = {"file": name, "dropout": dropout, "noise": noise, "policy": policy,
                        "arm": arm, "seed": seed, "branch_control_index": branch}
    observed = manifest["trials"]
    require(len(observed) == len(trials) and {case["file"]: case for case in observed} == trials,
            "Manifest trials differ from the frozen study matrix or branch times")
    require(set(files) == set(trials) | snapshots, "Manifest contains missing or extra files")
    require(manifest["physical_steps"] == len(trials) * round(baseline["duration"] / dt), "Wrong manifest physical-step count")
    return list(trials.values()), historical


def load_run(output):
    prior_raw = (HERE / "protocol.json").read_bytes()
    robustness_raw = (HERE / "robustness_protocol.json").read_bytes()
    frozen = (HERE / PROTOCOL_NAME).read_bytes()
    prior, robustness, protocol = (json.loads(raw) for raw in (prior_raw, robustness_raw, frozen))
    prior_sha, robustness_sha, protocol_sha = (sha256(raw) for raw in (prior_raw, robustness_raw, frozen))
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(protocol["baseline_protocol_sha256"] == prior_sha
            and robustness["baseline_protocol_sha256"] == prior_sha
            and protocol["robustness_protocol_sha256"] == robustness_sha,
            "Protocol inputs have changed")
    require(manifest["version"] == protocol["version"] == 1
            and manifest["baseline_protocol_sha256"] == prior_sha
            and manifest["robustness_protocol_sha256"] == robustness_sha
            and manifest["protocol_sha256"] == protocol_sha
            and manifest["runner_sha256"] == sha256((HERE / "run_sustained.py").read_bytes())
            and manifest["upstream_commit"] == prior["upstream_commit"], "Incorrect run provenance")
    require((output / PROTOCOL_NAME).read_bytes() == frozen
            and manifest["files_sha256"].get(PROTOCOL_NAME) == protocol_sha, "Frozen protocol snapshot mismatch")
    require(protocol["development_seeds"] == robustness["seeds"]
            and protocol["local_noise_seed_offset"] == robustness["local_noise_seed_offset"]
            and not set(protocol["development_seeds"]) & set(protocol["holdout_seeds"]), "Seed lists disagree or overlap")
    require(prior["hold_duration_s"] == 0.3 and protocol["evaluation"]["alternative_hold_s"] == 0.6
            and protocol["evaluation"]["post_window_s"] == 2
            and protocol["evaluation"]["confirmation_deadline_s"] == 1.2, "Frozen assessment windows changed")
    return prior, protocol, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="directory containing the recorded phase")
    args = parser.parse_args()
    baseline, protocol, manifest = load_run(args.run)
    trials, historical = expected_trials(args.run, manifest, protocol, baseline)
    cases = []
    residual = 0.0
    for case in trials:
        name = case["file"]
        try:
            rows, csv_hash = read_trace(args.run / name, COLUMNS, manifest["files_sha256"][name])
            case_residual, stats = audit_case(rows, baseline, protocol, case)
            if historical:
                expected = historical[case["seed"]]
                fields = ("firstStaleControlS", "resumeControlS", "confirmedAfterTriggerS")
                require(vector(stats, fields) == vector(expected, fields), "Mechanism changed the pre-branch confirmation")
                if case["arm"] == "continue-noise":
                    require(stats["firstReexceedAfterTriggerS"] == expected["firstReexceedAfterTriggerS"],
                            "The continued-noise arm did not reproduce the published re-exceed time")
        except (ValueError, KeyError) as error:
            raise ValueError(f"{name}: {error}") from error
        residual = max(residual, case_residual)
        cases.append({**case, "csvSha256": csv_hash, **stats})
    print(json.dumps({
        "phase": manifest["phase"],
        "protocolSha256": manifest["protocol_sha256"],
        "baselineProtocolSha256": manifest["baseline_protocol_sha256"],
        "robustnessProtocolSha256": manifest["robustness_protocol_sha256"],
        "runnerSha256": manifest["runner_sha256"],
        "maxForceBalanceResidualN": residual,
        "energyToleranceJ": ENERGY_TOLERANCE_J,
        "cases": cases,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
