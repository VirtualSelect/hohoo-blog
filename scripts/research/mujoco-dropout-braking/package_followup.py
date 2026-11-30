"""Build or verify the two source and evidence ZIPs for the three follow-up studies."""

import argparse
import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path

from package import SOURCES as BASELINE_SOURCES


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REPORTS = ROOT / "reports"
ARCHIVES = ROOT / "static/research/mujoco-sustained-stopping"
SOURCE_DIRECTORY = HERE.relative_to(ROOT)
ROUNDS = ("sustained", "staged", "guarded")
PUBLISHED_ROBUSTNESS = "mujoco-braking-robustness-20261129.json"


def archive_bytes(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            mode = 0o755 if Path(name).name == "reproduce.sh" else 0o644
            entry.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(entry, content)
    return output.getvalue()


def study_files():
    names = [*BASELINE_SOURCES, "plot_guarded.py"]
    for name in ROUNDS:
        names.extend((f"{name}_protocol.json", f"run_{name}.py", f"audit_{name}.py", f"select_{name}.py"))
    files = {(SOURCE_DIRECTORY / name).as_posix(): (HERE / name).read_bytes() for name in names}
    frozen = (REPORTS / PUBLISHED_ROBUSTNESS).read_bytes()
    protocol = json.loads((HERE / "sustained_protocol.json").read_bytes())
    if hashlib.sha256(frozen).hexdigest() != protocol["published_robustness_report_sha256"]:
        raise ValueError("The published baseline report differs from the frozen protocol.")
    return {
        **files,
        f"reports/{PUBLISHED_ROBUSTNESS}": frozen,
        "README.md": (HERE / "FOLLOWUP.md").read_bytes(),
        "reproduce.sh": (HERE / "reproduce_followup.sh").read_bytes(),
    }


def counterexample_files():
    sustained = json.loads((REPORTS / "mujoco-sustained-stopping-20261129.json").read_bytes())
    staged = json.loads((REPORTS / "mujoco-staged-braking-20261130.json").read_bytes())
    guarded = json.loads((REPORTS / "mujoco-guarded-braking-20261130.json").read_bytes())
    groups = (
        (sustained["counterexamples"], "file", sustained["stages"]["holdout"]["manifest"]),
        (staged["newCounterexample"]["traces"], "path", staged["stages"]["holdout"]["manifest"]),
        (guarded["retained2017Traces"], "path", guarded["stages"]["matrix"]["manifest"]),
    )
    files, hashes = {}, {}
    for traces, path_key, manifest in groups:
        for trace in traces:
            relative = Path(trace[path_key])
            if len(relative.parts) != 2 or relative.is_absolute() or ".." in relative.parts:
                raise ValueError(f"Invalid report-relative trajectory path: {relative}")
            name = (Path("reports") / relative).as_posix()
            if name in files:
                raise ValueError(f"Duplicate trajectory path: {relative}")
            content = (REPORTS / relative).read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            if digest != trace["sha256"] or digest != manifest["files_sha256"][relative.name]:
                raise ValueError(f"Archived trajectory differs from its report or manifest: {relative}")
            files[name] = content
            hashes[name] = digest
    checksums = "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items()))
    return {**files, "SHA256SUMS": checksums.encode()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify both checked-in archives")
    args = parser.parse_args()
    for name, files in (("study.zip", study_files()), ("counterexamples.zip", counterexample_files())):
        output = ARCHIVES / name
        content = archive_bytes(files)
        if args.check:
            if not output.is_file() or output.read_bytes() != content:
                parser.exit(1, f"Archive is missing or stale. Run {Path(__file__).name} to rebuild it.\n")
            print(f"Verified {output}")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(content)
            print(f"Wrote {output} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
