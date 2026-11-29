"""Audit the non-ideal local velocity channel against recorded physical trajectories."""

import argparse
import hashlib
import itertools
import json
import math
import random
import re
from collections import Counter
from pathlib import Path

from audit import HERE, REQUIRED, check_dynamics, metric, read_trace, require, stable


PROTOCOL_FILE = "robustness_protocol.json"
SEEDS = [17, 31, 43, 59, 73, 83, 97, 107, 113, 131, 149, 163]
UPSTREAM_POSITION = ("observed_x", "observed_y")
UPSTREAM_VELOCITY = ("estimated_vx", "estimated_vy")
LOCAL_SAMPLE = ("local_capture_t", "local_vx", "local_vy")
LOCAL_COLUMNS = ("local_sent_delay_ms", *LOCAL_SAMPLE, "local_used")
BASE_COLUMNS = tuple(key for key in REQUIRED if key not in LOCAL_SAMPLE)
COLUMNS = (*BASE_COLUMNS, *UPSTREAM_POSITION, *UPSTREAM_VELOCITY, *LOCAL_COLUMNS)
VALUE_TOLERANCE = 1e-9
POSITIVE_POWER_W = 1e-12


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def load_protocols(output):
    baseline_raw = (HERE / "protocol.json").read_bytes()
    baseline = json.loads(baseline_raw)
    baseline_hash = sha256(baseline_raw)
    protocol_raw = (HERE / PROTOCOL_FILE).read_bytes()
    protocol = json.loads(protocol_raw)
    protocol_hash = sha256(protocol_raw)
    require((output / PROTOCOL_FILE).read_bytes() == protocol_raw,
            "Output protocol differs from the frozen protocol")
    require(protocol["version"] == 1 and protocol["baseline_protocol_sha256"] == baseline_hash
            and protocol["seeds"] == SEEDS and protocol["local_noise_seed_offset"] == 69000,
            "Frozen inputs disagree with the robustness contract")
    require(bool(protocol["profiles"]), "There are no local sensor profiles")
    for name, profile in protocol["profiles"].items():
        require(re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", name), f"Invalid profile name: {name}")
        delays = profile["delay_ms"]
        require(bool(delays) and all(type(delay) is int and delay >= 0 for delay in delays),
                f"Invalid delay pattern: {name}")
        require(type(profile["max_age_ms"]) is int and profile["max_age_ms"] >= 0,
                f"Invalid age limit: {name}")
        require(math.isfinite(profile["noise_mps"]) and profile["noise_mps"] >= 0,
                f"Invalid velocity noise: {name}")
        require(all(type(start) is int and type(end) is int and 0 <= start < end
                    for start, end in profile["drop_ms"]), f"Invalid send-drop window: {name}")
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(manifest["baseline_protocol_sha256"] == baseline_hash
            and manifest["protocol_sha256"] == protocol_hash
            and manifest["runner_sha256"] == sha256((HERE / "run_robustness.py").read_bytes()),
            "Manifest hashes disagree with the source files")
    require(manifest["files_sha256"].get(PROTOCOL_FILE) == protocol_hash,
            "Manifest file list hashes the wrong protocol")
    return baseline, protocol, manifest


def vector(row, columns):
    return tuple(row[column] for column in columns)


def near_vector(recorded, expected):
    return all(actual is not None and abs(actual - reference) <= VALUE_TOLERANCE
               for actual, reference in zip(recorded, expected))


def clip(value, limit):
    return min(limit, max(-limit, value))


def check_upstream(rows, baseline):
    """Reconstruct the pinned EMA and validate the position controller on fresh steps."""
    kp, kd, tau = (baseline["parameters"][key] for key in ("kp", "kd", "tau"))
    last_capture = -1.0
    position = (0.0, 0.0)
    velocity = (0.0, 0.0)
    for row in rows:
        capture = row["capture_t"]
        observed = vector(row, UPSTREAM_POSITION)
        if row["control_tick"] and capture != last_capture:
            if last_capture >= 0:
                elapsed = capture - last_capture
                alpha = -math.expm1(-elapsed / tau)
                velocity = tuple(prior + alpha * ((new - old) / elapsed - prior)
                                 for new, old, prior in zip(observed, position, velocity))
            last_capture = capture
            position = observed
        require(capture == last_capture and near_vector(observed, position),
                "Upstream observation did not stay fixed between arrivals")
        require(near_vector(vector(row, UPSTREAM_VELOCITY), velocity), "Wrong upstream EMA velocity")
        if row["control_tick"] and not row["stale"]:
            expected = (0.0, 0.0) if capture < 0 else tuple(
                clip(kp * (goal - sample) - kd * speed, baseline["force_limit"])
                for goal, sample, speed in zip(baseline["goal"], position, velocity)
            )
            require(near_vector(vector(row, ("fx", "fy")), expected), "Wrong fresh-position force")


def check_local_channel(rows, baseline, profile, seed, seed_offset):
    """Find the newest arrived capture directly from the full list of sends."""
    period_ms = round(1000 * baseline["control_period"])
    require(math.isclose(period_ms / 1000, baseline["control_period"]),
            "Expected a whole millisecond control period")
    steps_per_control = round(baseline["control_period"] / baseline["timestep"])
    rng = random.Random(seed_offset + seed)
    sent_packets = []
    used_ages = Counter()
    expired_ages = Counter()
    no_candidate = positive_power = dropped_sends = 0
    for index, row in enumerate(rows):
        if not row["control_tick"]:
            require(all(row[key] is None for key in LOCAL_COLUMNS), "Local fields outside a control tick")
            continue
        control_index = index // steps_per_control
        decision_ms = control_index * period_ms
        pre_velocity = vector(rows[index - 1], ("vx", "vy")) if index else (0.0, 0.0)
        measured = tuple(speed + rng.gauss(0, 1) * profile["noise_mps"] for speed in pre_velocity)
        send_dropped = any(start <= decision_ms < end for start, end in profile["drop_ms"])
        delay = None if send_dropped else profile["delay_ms"][control_index % len(profile["delay_ms"])]
        require(row["local_sent_delay_ms"] == delay, "Local send delay or dropped send disagrees with protocol")
        if delay is not None:
            sent_packets.append((decision_ms + delay, decision_ms, measured))
        candidate = next((packet for packet in reversed(sent_packets) if packet[0] <= decision_ms), None)
        if candidate is None:
            age_ms = None
            require(all(row[key] is None for key in LOCAL_SAMPLE), "Recorded local sample arrived too early")
        else:
            _, capture_ms, velocity = candidate
            age_ms = decision_ms - capture_ms
            require(near_vector(vector(row, LOCAL_SAMPLE), (capture_ms / 1000, *velocity)),
                    "Local candidate time or measured velocity disagrees with the protocol")
        use_local = bool(row["stale"] and age_ms is not None and age_ms <= profile["max_age_ms"])
        require(row["local_used"] == int(use_local), "Wrong local sample eligibility decision")
        if not row["stale"]:
            continue
        dropped_sends += send_dropped
        if use_local:
            used_ages[age_ms] += 1
            expected = tuple(clip(-baseline["braking_gain"] * speed, baseline["force_limit"])
                             for speed in velocity)
        else:
            expected = (0.0, 0.0)
            if age_ms is None:
                no_candidate += 1
            else:
                expired_ages[age_ms] += 1
        force = vector(row, ("fx", "fy"))
        require(near_vector(force, expected), "Wrong force in local velocity mode or zero-force fallback")
        positive_power += math.fsum(effort * speed for effort, speed in zip(force, pre_velocity)) > POSITIVE_POWER_W
    return {
        "localUsedControlTicks": sum(used_ages.values()),
        "localFallbackControlTicks": no_candidate + sum(expired_ages.values()),
        "localNoCandidateControlTicks": no_candidate,
        "localTooOldControlTicks": sum(expired_ages.values()),
        "localDroppedSendsLossControlTicks": dropped_sends,
        "localUsedAgeMs": {
            "min": min(used_ages, default=None),
            "max": max(used_ages, default=None),
            "histogram": dict(sorted(used_ages.items())),
        },
        "localTooOldAgeMsHistogram": dict(sorted(expired_ages.items())),
        "positivePowerLossControlTicks": positive_power,
    }


def reexceed_metrics(rows, baseline, stopping):
    confirmation = stopping["confirmedAfterTriggerS"]
    if confirmation is None:
        return {"reexceededHoldSpeedAfterConfirmation": None, "firstReexceedAfterTriggerS": None}
    start = stopping["firstStaleControlS"]
    dt = baseline["timestep"]
    # CSV rows are states after integration. The recovery control step itself is excluded.
    first_after = round((start + confirmation) / dt)
    stop = (len(rows) if stopping["resumeControlS"] is None
            else round(stopping["resumeControlS"] / dt))
    crossing = next((stable(row["t"] - start) for row in rows[first_after:stop]
                     if math.hypot(row["vx"], row["vy"]) > baseline["hold_speed_m_s"]), None)
    return {"reexceededHoldSpeedAfterConfirmation": crossing is not None,
            "firstReexceedAfterTriggerS": crossing}


def audit_case(rows, baseline, dropout, profile, seed, seed_offset):
    require(all(row[key] is not None for row in rows for key in
                (*BASE_COLUMNS, *UPSTREAM_POSITION, *UPSTREAM_VELOCITY)), "Missing physical or upstream value")
    physics_rows = [{**row, **dict.fromkeys(LOCAL_SAMPLE)} for row in rows]
    residual = check_dynamics(physics_rows, baseline, dropout, "hold", baseline["fresh_limit"])
    check_upstream(rows, baseline)
    stats = check_local_channel(rows, baseline, profile, seed, seed_offset)
    stopping = metric(rows, baseline)
    return residual, {**stopping, **stats, **reexceed_metrics(rows, baseline, stopping)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="recorded robustness run directory")
    args = parser.parse_args()
    baseline, protocol, manifest = load_protocols(args.run)
    cases = []
    residual = 0.0
    fingerprints = manifest["files_sha256"]
    combinations = {
        f"{dropout}__{profile}__{seed}.csv.gz": (dropout, profile, seed)
        for dropout, profile, seed in itertools.product(baseline["dropouts"], protocol["profiles"], protocol["seeds"])
    }
    require(set(fingerprints) == {PROTOCOL_FILE, *combinations}, "Missing or extra manifest cases")
    for filename, (dropout, profile, seed) in combinations.items():
        try:
            rows, csv_hash = read_trace(args.run / filename, COLUMNS, fingerprints[filename])
            case_residual, stats = audit_case(rows, baseline, dropout, protocol["profiles"][profile],
                                              seed, protocol["local_noise_seed_offset"])
        except ValueError as error:
            raise ValueError(f"{filename}: {error}") from error
        residual = max(residual, case_residual)
        cases.append({"dropout": dropout, "profile": profile, "seed": seed, "trace": filename,
                      "csvSha256": csv_hash, **stats})
    print(json.dumps({
        "baselineProtocolSha256": manifest["baseline_protocol_sha256"],
        "protocolSha256": manifest["protocol_sha256"],
        "runnerSha256": manifest["runner_sha256"],
        "maxForceBalanceResidualN": residual,
        "positivePowerThresholdW": POSITIVE_POWER_W,
        "cases": cases,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
