"""Arrhenius diffusivity and one-dimensional Fick second-law solvers."""

import math
from typing import Literal, Sequence

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve

from edx_core.validation_center.guards import DomainValidator

MODEL_ID = "EDX-DIFF-FICK-1975"
REFERENCE = (
    "Crank, J. (1975), The Mathematics of Diffusion, 2nd edition, "
    "Oxford University Press."
)
GAS_CONSTANT_J_PER_MOL_K = 8.31446261815324


def arrhenius_diffusivity_m2_s(
    temperature_k: float,
    pre_exponential_m2_s: float,
    activation_energy_j_mol: float,
    validator: DomainValidator,
) -> float:
    """Calculate D=D0 exp(-Q/RT) in m²/s for T [K], Q [J/mol], R [J/(mol K)]; Crank, The Mathematics of Diffusion (1975)."""
    validator.validate_temperature(MODEL_ID, temperature_k)
    if not math.isfinite(pre_exponential_m2_s) or pre_exponential_m2_s < 0.0:
        raise ValueError("Pre-exponential diffusivity must be finite and non-negative")
    if not math.isfinite(activation_energy_j_mol) or activation_energy_j_mol < 0.0:
        raise ValueError("Activation energy must be finite and non-negative")
    return pre_exponential_m2_s * math.exp(
        -activation_energy_j_mol / (GAS_CONSTANT_J_PER_MOL_K * temperature_k)
    )


def solve_fick_1d(
    initial_concentration: Sequence[float],
    diffusivity_m2_s: float,
    dx_m: float,
    dt_s: float,
    steps: int,
    method: Literal["explicit", "implicit"] = "explicit",
) -> list[float]:
    """Solve ∂c/∂t=D∂²c/∂x² on a uniform grid [m,s,m²/s], zero-flux ends; Crank, The Mathematics of Diffusion (1975)."""
    concentration = np.asarray(initial_concentration, dtype=float)
    if concentration.ndim != 1 or concentration.size < 3:
        raise ValueError("At least three one-dimensional concentration nodes are required")
    if not np.all(np.isfinite(concentration)):
        raise ValueError("Concentrations must be finite")
    if not math.isfinite(diffusivity_m2_s) or diffusivity_m2_s < 0.0:
        raise ValueError("Diffusivity must be finite and non-negative")
    if not math.isfinite(dx_m) or dx_m <= 0.0 or not math.isfinite(dt_s) or dt_s <= 0.0:
        raise ValueError("Grid spacing and time step must be positive and finite")
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 0:
        raise ValueError("steps must be a non-negative integer")
    if method not in ("explicit", "implicit"):
        raise ValueError("method must be 'explicit' or 'implicit'")

    ratio = diffusivity_m2_s * dt_s / dx_m**2
    if diffusivity_m2_s == 0.0 or steps == 0:
        return concentration.tolist()
    if method == "explicit" and ratio > 0.5:
        raise ValueError("Explicit scheme is unstable when D*dt/dx² exceeds 0.5")

    node_count = concentration.size
    if method == "explicit":
        for _ in range(steps):
            updated = concentration.copy()
            updated[0] = concentration[0] + 2.0 * ratio * (
                concentration[1] - concentration[0]
            )
            updated[-1] = concentration[-1] + 2.0 * ratio * (
                concentration[-2] - concentration[-1]
            )
            updated[1:-1] = concentration[1:-1] + ratio * (
                concentration[2:] - 2.0 * concentration[1:-1] + concentration[:-2]
            )
            concentration = updated
        return concentration.tolist()

    diagonal = np.full(node_count, 1.0 + 2.0 * ratio)
    lower = np.full(node_count - 1, -ratio)
    upper = np.full(node_count - 1, -ratio)
    upper[0] = -2.0 * ratio
    lower[-1] = -2.0 * ratio
    matrix = diags((lower, diagonal, upper), offsets=(-1, 0, 1), format="csc")
    for _ in range(steps):
        concentration = np.asarray(spsolve(matrix, concentration), dtype=float)
    return concentration.tolist()
