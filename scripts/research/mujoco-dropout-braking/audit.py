"""Independently audit CSV trajectories and compute the frozen stopping metrics."""

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
REQUIRED = (
    "t", "x", "y", "vx", "vy", "fx", "fy", "control_tick", "capture_t",
    "stale", "local_capture_t", "local_vx", "local_vy",
)
STATE = ("x", "y", "vx", "vy", "fx", "fy")
TOLERANCE = 1e-6


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stable(value):
    return None if value is None else round(value, 9)


def read_trace(file, fields, expected_hash):
    compressed = file.read_bytes()
    require(hashlib.sha256(compressed).hexdigest() == expected_hash, f"Trace hash mismatch: {file}")
    raw = gzip.decompress(compressed)
    reader = csv.DictReader(raw.decode("utf-8").splitlines())
    require(set(fields).issubset(reader.fieldnames or ()), f"Incomplete trace: {file}")
    rows = [{key: None if row[key] == "" else float(row[key]) for key in fields}
            for row in reader]
    require(all(value is None or math.isfinite(value) for row in rows for value in row.values()),
            f"Non-finite trace: {file}")
    return rows, hashlib.sha256(raw).hexdigest()


def check_dynamics(rows, protocol, dropout, policy, threshold):
    dt = protocol["timestep"]
    ticks = round(protocol["control_period"] / dt)
    delay = round(protocol["delay"] / dt)
    require(len(rows) == round(protocol["duration"] / dt), "Wrong trace length")
    previous_v = (0.0, 0.0)
    previous_xy = (0.0, 0.0)
    previous_force = (0.0, 0.0)
    previous_capture = -1.0
    stale = False
    peak_residual = 0.0
    for i, row in enumerate(rows):
        time = i * dt
        tick = i % ticks == 0
        require(abs(row["t"] - (time + dt)) < TOLERANCE
                and row["control_tick"] == int(tick), "Timing disagrees with protocol")
        if tick:
            capture = row["capture_t"]
            arrival = i - delay
            captured_at = arrival * dt
            dropped = dropout != "none" and captured_at >= protocol["drop_start"] - 1e-9 and (
                dropout == "permanent" or captured_at < protocol["drop_end"] - 1e-9
            )
            expected_capture = (captured_at if arrival >= 0 and arrival % ticks == 0 and not dropped
                                else previous_capture)
            require(abs(capture - expected_capture) < TOLERANCE, "Unexpected sample arrival")
            stale = capture >= 0 and time - capture > threshold + 1e-9
            previous_capture = capture
        require(row["stale"] == int(stale), "Stale state differs from capture age")
        force = (row["fx"], row["fy"])
        require(tick or force == previous_force, "Force changed between control ticks")
        velocity = (row["vx"], row["vy"])
        position = (row["x"], row["y"])
        require(all(abs(after - before - dt * speed) < TOLERANCE
                    for after, before, speed in zip(position, previous_xy, velocity)),
                "Position did not follow the recorded step velocity")
        peak_residual = max(peak_residual, *(abs(
            protocol["mass"] * (current - prior) / dt - effort
        ) for current, prior, effort in zip(velocity, previous_v, force)))
        limit = protocol["force_limit"]
        require(all(abs(effort) <= limit + TOLERANCE for effort in force), "Force exceeded limit")
        sample = (row["local_capture_t"], row["local_vx"], row["local_vy"])
        if tick and stale and policy == "brake-local-velocity":
            require(all(value is not None for value in sample), "Missing local velocity")
            require(abs(sample[0] - time) < TOLERANCE, "Stale local measurement")
            for observed, prior, effort in zip(sample[1:], previous_v, force):
                expected = max(-limit, min(limit, -protocol["braking_gain"] * observed))
                require(abs(observed - prior) < TOLERANCE, "Local sample differs from pre-step speed")
                require(abs(effort - expected) < TOLERANCE, "Wrong braking force")
        else:
            require(all(value is None for value in sample), "Unexpected local velocity")
        if stale and policy in ("zero", "brake-no-velocity"):
            require(max(abs(effort) for effort in force) < TOLERANCE, "Zero force fallback failed")
        previous_v = velocity
        previous_xy = position
        previous_force = force
    require(peak_residual < TOLERANCE, "F=m*a failed")
    return peak_residual


def metric(rows, protocol):
    dt = protocol["timestep"]
    start = next((i for i, row in enumerate(rows) if row["stale"]), None)
    result = {
        "firstStaleControlS": None, "resumeControlS": None, "lossObservedS": None,
        "pathAtComparisonWindowM": None, "peakOffsetDuringLossM": None,
        "lowSpeedStartAfterTriggerS": None, "confirmedAfterTriggerS": None,
        "stopDistanceM": None, "longestLowSpeedDuringLossS": None,
        "endOfLossSpeedMps": None, "saturatedLossSteps": None,
        "stoppingOutcome": "not-triggered",
    }
    tail = protocol["success"]
    tail_count = round(tail["last_seconds"] / dt)
    result["targetTailPassed"] = all(
        math.hypot(row["x"] - protocol["goal"][0], row["y"] - protocol["goal"][1])
        < tail["distance_m"] and math.hypot(row["vx"], row["vy"]) < tail["speed_m_s"]
        for row in rows[-tail_count:]
    )
    if start is None:
        return result
    stop = next((i for i in range(start + 1, len(rows)) if not rows[i]["stale"]), len(rows))
    offsets, paths = [], []
    start_x, start_y = (rows[start - 1]["x"], rows[start - 1]["y"]) if start else (0, 0)
    last_x, last_y = start_x, start_y
    travelled = 0.0
    low_since = None
    longest_low = 0
    hold = round(protocol["hold_duration_s"] / dt)
    for i, row in enumerate(rows[start:stop]):
        travelled += math.hypot(row["x"] - last_x, row["y"] - last_y)
        last_x, last_y = row["x"], row["y"]
        offsets.append(math.hypot(last_x - start_x, last_y - start_y))
        paths.append(travelled)
        if math.hypot(row["vx"], row["vy"]) <= protocol["hold_speed_m_s"]:
            if low_since is None:
                low_since = i
            longest_low = max(longest_low, i - low_since)
            if i - low_since == hold and result["confirmedAfterTriggerS"] is None:
                result["lowSpeedStartAfterTriggerS"] = stable((low_since + 1) * dt)
                result["confirmedAfterTriggerS"] = stable((i + 1) * dt)
                result["stopDistanceM"] = stable(paths[low_since])
        else:
            low_since = None
    comparison = round(protocol["comparison_window_s"] / dt)
    result.update(
        firstStaleControlS=stable(start * dt),
        resumeControlS=stable(stop * dt) if stop != len(rows) else None,
        lossObservedS=stable((stop - start) * dt),
        pathAtComparisonWindowM=stable(paths[comparison - 1]) if len(paths) >= comparison else None,
        peakOffsetDuringLossM=stable(max(offsets)),
        longestLowSpeedDuringLossS=stable(longest_low * dt),
        endOfLossSpeedMps=stable(math.hypot(rows[stop - 1]["vx"], rows[stop - 1]["vy"])),
        saturatedLossSteps=sum(max(abs(row["fx"]), abs(row["fy"]))
                               >= protocol["force_limit"] * (1 - 2e-7) for row in rows[start:stop]),
        stoppingOutcome=("confirmed" if result["confirmedAfterTriggerS"] is not None
                         else "not-confirmed-during-loss"),
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    frozen = (HERE / "protocol.json").read_bytes()
    protocol = json.loads(frozen)
    protocol_hash = hashlib.sha256(frozen).hexdigest()
    manifest = json.loads((args.run / "manifest.json").read_text(encoding="utf-8"))
    require((args.run / "protocol.json").read_bytes() == frozen
            and manifest["protocol_sha256"] == protocol_hash
            and manifest["upstream_commit"] == protocol["upstream_commit"],
            "Run manifest differs from the frozen inputs")
    repo_head = subprocess.check_output(
        ["git", "-C", str(args.repo), "rev-parse", "HEAD"], text=True
    ).strip()
    require(repo_head == protocol["upstream_commit"], "Audit needs the pinned companion checkout")
    archive_path = Path("evidence/planar-reliability-20261011")
    original = args.repo / archive_path
    original_manifest = (original / "manifest.json").read_bytes()
    pinned_manifest = subprocess.check_output(
        ["git", "-C", str(args.repo), "show", f"HEAD:{archive_path.as_posix()}/manifest.json"]
    )
    require(original_manifest == pinned_manifest, "Baseline manifest differs from the pinned archive")
    archived_files = json.loads(original_manifest)["files"]
    results_bytes = (original / "results.json").read_bytes()
    require(hashlib.sha256(results_bytes).hexdigest() == archived_files["results.json"],
            "Archive results hash mismatch")
    archived = {(r["dropout"], r["policy"], r["seed"]): r["trace"]
                for r in json.loads(results_bytes) if r["section"] == "dropout"}
    require(set(archived) == set(itertools.product(protocol["dropouts"], ("hold", "zero", "fade"),
                                                  protocol["seeds"])), "Incomplete baseline archive")
    cases = []
    residual = 0.0
    archive_difference = 0.0
    for dropout, seed in itertools.product(protocol["dropouts"], protocol["seeds"]):
        series = {}
        for policy in protocol["policies"]:
            name = f"{dropout}__{policy}__{seed}.csv.gz"
            rows, fingerprint = read_trace(args.run / name, REQUIRED, manifest["files_sha256"][name])
            residual = max(residual, check_dynamics(rows, protocol, dropout, policy,
                                                       protocol["fresh_limit"]))
            stats = metric(rows, protocol)
            cases.append({"dropout": dropout, "seed": seed, "policy": policy,
                          "trace": name, "csvSha256": fingerprint, **stats})
            series[policy] = [tuple(row[k] for k in STATE) for row in rows]
            if (dropout, policy, seed) in archived:
                trail = archived[(dropout, policy, seed)]
                old, _ = read_trace(original / trail, STATE, archived_files[trail])
                require(len(old) == len(rows), "Archive length changed")
                archive_difference = max(archive_difference, max(
                    abs(a[k] - b[k]) for a, b in zip(rows, old) for k in STATE
                ))
        stale_time = cases[-1]["firstStaleControlS"]
        require(all(case["firstStaleControlS"] == stale_time
                    and case["resumeControlS"] == cases[-1]["resumeControlS"]
                    for case in cases[-len(protocol["policies"]):]), "Unpaired loss windows")
        start = len(rows) if stale_time is None else round(stale_time / protocol["timestep"])
        require(all(trace[:start] == series["hold"][:start] for trace in series.values()),
                "Policies diverged before stale control")
        require(series["brake-no-velocity"] == series["zero"], "Missing feedback did not match zero")
    require(archive_difference < TOLERANCE, "Baseline differs from original archive")
    smoke = []
    for i, threshold in enumerate(protocol["smoke"]["fresh_limits"]):
        name = f"smoke__{i}.csv.gz"
        rows, fingerprint = read_trace(args.run / name, REQUIRED, manifest["files_sha256"][name])
        check_dynamics(rows, protocol, protocol["smoke"]["dropout"], protocol["smoke"]["policy"], threshold)
        measured = metric(rows, protocol)["firstStaleControlS"]
        require(measured == protocol["smoke"]["expected_trigger_s"][i], "Threshold edit did not move onset")
        smoke.append({"thresholdS": threshold, "firstStaleControlS": measured, "csvSha256": fingerprint})
    print(json.dumps({
        "protocolSha256": protocol_hash,
        "tolerance": TOLERANCE,
        "maxBaselineAbsDifference": archive_difference,
        "maxForceBalanceResidualN": residual,
        "smoke": smoke,
        "cases": cases,
    }, indent=2))


if __name__ == "__main__":
    main()
