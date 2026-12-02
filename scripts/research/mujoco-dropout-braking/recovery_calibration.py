"""Estimate the planar acceleration ratio from commands and fresh position samples."""

import math
from collections import deque

import numpy as np


class Calibration:
    """Match each arrived position sample to command integrals at its capture time."""

    def __init__(self, period, physical_step):
        physical_steps = round(period / physical_step)
        if physical_steps < 1 or not math.isclose(physical_steps * physical_step, period):
            raise ValueError("A control period must contain a whole number of physical steps")
        self.period = period
        self.displacement_scale = physical_step**2 * physical_steps * (physical_steps + 1) / 2
        self.impulse = np.zeros(2)
        self.command_displacements = []
        self.observations = {}

    def advance(self, previous_command, control_tick):
        """Integrate the command held over the preceding 20 ms control period."""
        if control_tick != len(self.command_displacements):
            raise ValueError("Expected consecutive control ticks starting at zero")
        displacement = np.zeros(2)
        if control_tick:
            displacement = (self.command_displacements[-1] + self.period * self.impulse
                            + self.displacement_scale * previous_command)
            self.impulse = self.impulse + self.period * previous_command
        self.command_displacements.append(displacement)
        return self.impulse

    def observe(self, capture, observed):
        """Register a fresh, arrived sample using its capture time in seconds."""
        tick = round(capture / self.period)
        if (tick < 0 or tick >= len(self.command_displacements)
                or not math.isclose(capture, tick * self.period, rel_tol=0, abs_tol=1e-9)):
            raise ValueError("No command displacement for the position capture")
        self.observations[tick] = np.array(observed, dtype=float)

    def fit(self, known_rest=False):
        """Fit one ratio for both axes, removing initial positions and optionally velocities."""
        ticks = list(self.observations)
        if len(ticks) < 12:
            return 1.0
        time = np.asarray(ticks) * self.period
        command_displacement = np.asarray([self.command_displacements[tick] for tick in ticks])
        position = np.asarray(list(self.observations.values()))
        if not np.isfinite(command_displacement).all() or not np.isfinite(position).all():
            return 1.0
        command_displacement -= command_displacement.mean(axis=0)
        position -= position.mean(axis=0)
        if not known_rest:
            time -= time.mean()
            time_norm = time @ time
            command_displacement -= np.outer(time, (time @ command_displacement) / time_norm)
            position -= np.outer(time, (time @ position) / time_norm)
        excitation = float(np.sum(command_displacement**2))
        if not math.isfinite(excitation) or excitation < 1e-5:
            return 1.0
        ratio = float(np.sum(command_displacement * position)) / excitation
        return min(1.25, max(0.75, ratio)) if math.isfinite(ratio) else 1.0


class CalibratedObserver:
    """Retain velocity and impulse separately so calibration also applies to older samples."""

    def __init__(self, window=0):
        self.recent = deque(maxlen=window) if window else None
        self.mean_measurement = np.zeros(2)
        self.mean_impulse = np.zeros(2)
        self.total_samples = 0

    @property
    def samples(self):
        return len(self.recent) if self.recent is not None else self.total_samples

    def update(self, measurement, impulse, ratio):
        if self.recent is None:
            self.total_samples += 1
            self.mean_measurement += (measurement - self.mean_measurement) / self.total_samples
            self.mean_impulse += (impulse - self.mean_impulse) / self.total_samples
        else:
            self.recent.append((measurement.copy(), impulse.copy()))
            measurements, impulses = zip(*self.recent)
            self.mean_measurement = np.mean(measurements, axis=0)
            self.mean_impulse = np.mean(impulses, axis=0)
        return self.mean_measurement + ratio * (impulse - self.mean_impulse)
