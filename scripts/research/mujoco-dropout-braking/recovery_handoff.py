"""Apply a fixed recovery handoff to commands from the original position controller."""

from collections.abc import Callable

import numpy as np


BLEND_WEIGHTS = (1 / 3, 2 / 3, 1.0)
WEIGHTS_BY_MODE = {
    "pd": (1.0,),
    "local": (0.0,),
    "blend-output": BLEND_WEIGHTS,
    "blend-damping": BLEND_WEIGHTS,
}


class Handoff:
    def __init__(self, mode: str):
        self.mode = mode
        self.weights = WEIGHTS_BY_MODE[mode]
        self._next_step = None
        self._anchor = None

    def reset(self, last_braking_command: np.ndarray) -> None:
        """Arm recovery and retain the last command before communication returns."""
        self._next_step = 0
        if self.mode == "blend-output":
            self._anchor = last_braking_command.copy()

    def command(
        self,
        upstream_velocity: np.ndarray,
        local_velocity: np.ndarray,
        compute: Callable[[np.ndarray], np.ndarray],
    ) -> tuple[np.ndarray, int, float | None]:
        """Compute a command and report its one-based handoff step and upstream weight."""
        index = self._next_step
        if index is None:
            return compute(upstream_velocity), 0, None

        step = index + 1
        self._next_step = step if step < len(self.weights) else None
        weight = self.weights[index]
        if weight == 1.0:
            return compute(upstream_velocity), step, weight
        if weight == 0.0:
            return compute(local_velocity), step, weight
        if self.mode == "blend-output":
            # Interpolate from the same final braking command at every recovery step.
            output = (1 - weight) * self._anchor + weight * compute(upstream_velocity)
        else:
            # Apply the original command limiter after mixing the damping input.
            velocity = (1 - weight) * local_velocity + weight * upstream_velocity
            output = compute(velocity)
        return output, step, weight
