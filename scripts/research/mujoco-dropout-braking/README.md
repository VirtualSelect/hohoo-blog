# MuJoCo braking study

This package reproduces two simulation studies on braking after the loss of remote position observations. The first compares control strategies. The follow-up tests delayed, noisy or missing local velocity samples.

## Reproduce the simulations

Prepare Git, a POSIX shell and Python 3.12. From the directory where you extracted the ZIP, run the following commands.

```sh
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git companion
git -C companion checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61

python3.12 -m venv .venv
.venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
PYTHON="$PWD/.venv/bin/python" sh reproduce.sh ./companion ./evidence
```

The output directory must be new and its parent must exist. Omit `PYTHON` to use `python3.12` from your `PATH`.

| Output | Contents |
| --- | --- |
| `evidence/dropout/` | Frozen protocol, manifest, 45 simulation traces and two threshold traces |
| `evidence/dropout-audit.json` | Independent audit of the first study |
| `evidence/robustness/` | Frozen protocol, manifest and 360 simulation traces |
| `evidence/robustness-audit.json` | Independent audit of the follow-up study |

## Regenerate the figures

The figures use the recorded simulation traces. To regenerate them, install Matplotlib in the same environment.

```sh
.venv/bin/python -m pip install 'matplotlib==3.10.8'
.venv/bin/python -B plot.py --baseline ./evidence/dropout --robustness ./evidence/robustness --out ./figures
```

### Published evidence

The published JSON files contain the recorded manifest and audit for each study. The published environment was macOS arm64 with Python 3.12.14. Platform differences can affect byte-for-byte comparisons of floating-point output and gzip files.

- [Braking strategy comparison](https://huhohoo.com/research/mujoco-dropout-braking/dropout-results.json)
- [Local velocity robustness](https://huhohoo.com/research/mujoco-dropout-braking/robustness-results.json)
