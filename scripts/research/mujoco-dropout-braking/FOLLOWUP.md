# MuJoCo sustained stopping and low-speed braking

This archive contains the published baseline and three follow-up simulation studies. The baseline check establishes the high-noise trajectories used by the first follow-up. The three rounds then test sustained stopping, staged braking with low-speed holding, and limits on the position-restoring force.

## Reproduce the results

Prepare a POSIX shell, Git and Python 3.12. From the extracted study directory, run the commands below. The companion checkout provides the frozen MuJoCo model and its evidence.

```sh
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git companion
git -C companion checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61

python3.12 -m venv .venv
.venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
PYTHON="$PWD/.venv/bin/python" sh reproduce.sh ./companion ./evidence
```

The output directory must be new and its parent must exist. Omit `PYTHON` to use `python3.12` from your `PATH`. Allow at least 300 MB for the compressed trajectories and audits. Use a new output directory to retry an interrupted run.

| Location | Reproduced evidence |
| --- | --- |
| `evidence/baseline/` | Published braking-strategy and local-velocity robustness studies, with two audits |
| `evidence/sustained/` | Mechanism comparison, development matrix, frozen selection and holdout |
| `evidence/staged/` | Staged braking matrix, frozen selection, holdout and paired coasting control |
| `evidence/guarded/` | Position-force guard matrix, frozen selection and holdout |

Each follow-up contains `matrix-audit.json`, `selection.json` and `holdout-audit.json`. The sustained-stopping study also writes `mechanism-audit.json`. Each run has a manifest with the protocol, source and trajectory SHA-256 values. Candidate selection runs before its holdout for every study.

The verified environment was macOS arm64 with Python 3.12.14. The mechanism audit checks reproduced high-noise CSV hashes against the published report inside this archive. Reproduce in the verified environment if a different platform produces different floating-point bytes.

## Regenerate the seed 2017 figures

The figure script reads the guarded development trajectories and their manifest. Using the environment and output directory above, run these commands with a new figure directory.

```sh
.venv/bin/python -m pip install 'matplotlib==3.10.8'
.venv/bin/python -B scripts/research/mujoco-dropout-braking/plot_guarded.py \
  --run ./evidence/guarded/matrix --out ./figures
```

## Verify the retained counterexamples

The separate `counterexamples.zip` preserves the original compressed trajectories and report-relative names under `reports/`. Extract it into a different directory and verify every file from its root.

```sh
shasum -a 256 -c SHA256SUMS
```

The archive contains 14 trajectories. It includes the paired records for seeds 1035, 1038 and 1059, plus the original staged and guarded traces for seed 2017. In every trajectory, `t` is the physical time after the step. A `control_tick` value of `1` marks a command update at `t - 0.002` seconds.
