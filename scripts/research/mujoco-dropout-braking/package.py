"""Build or verify the reproducible source ZIP published alongside the studies."""

import argparse
import io
import stat
import zipfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[2] / "static/research/mujoco-dropout-braking/study.zip"
SOURCES = (
    "README.md",
    "audit.py",
    "audit_robustness.py",
    "plot.py",
    "protocol.json",
    "reproduce.sh",
    "robustness_protocol.json",
    "run.py",
    "run_robustness.py",
)


def archive_bytes():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name in sorted(SOURCES):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            mode = 0o755 if name == "reproduce.sh" else 0o644
            entry.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(entry, (HERE / name).read_bytes())
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the checked-in archive")
    args = parser.parse_args()
    content = archive_bytes()
    if args.check:
        if not ARCHIVE.is_file() or ARCHIVE.read_bytes() != content:
            parser.exit(1, f"Archive is missing or stale. Run {Path(__file__).name} to rebuild it.\n")
        print(f"Verified {ARCHIVE}")
    else:
        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVE.write_bytes(content)
        print(f"Wrote {ARCHIVE} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
