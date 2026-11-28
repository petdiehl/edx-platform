"""Transient one-dimensional heat conduction with convection and radiation."""

import math
from typing import Literal, Sequence

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve

from edx_core.validation_center.guards import DomainValidator

MODEL_ID = "EDX-HEAT-FOURIER-1D"
REFERENCE = (
    "Crank, J. (1975), The Mathematics of Diffusion, 2nd edition, "
    "Oxford University Press."
)
STEFAN_BOLTZMANN_W_M2_K4 = 5.670374419e-8


def solve_heat_transfer_1d(
    initial_temperature_k: Sequence[float],
    density_kg_m3: float,
    specific_heat_j_kg_k: float,
    conductivity_w_m_k: float,
    dx_m: float,
    dt_s: float,
    steps: int,
    *,
    geometry: Literal["plate", "cylinder"],
    convection_coefficient_w_m2_k: float = 0.0,
    ambient_temperature_k: float = 293.15,
    emissivity: float = 0.0,
    volumetric_heat_generation_w_m3: float = 0.0,
    validator: DomainValidator | None = None,
) -> dict[str, list[float]]:
    """Solve the symmetric half-domain using a fully implicit CN time step.

    The returned node order is core-to-surface. `temperature_history_k` contains
    each complete profile; surface and core histories are also returned directly.
    """
    domain = validator or DomainValidator()
    model = domain.model(MODEL_ID)
    if geometry not in model["valid_domain"]["geometry"]:
        raise ValueError(f"geometry must be one of {model['valid_domain']['geometry']}")

    temperature = np.asarray(initial_temperature_k, dtype=float)
    if temperature.ndim != 1 or temperature.size < 3:
        raise ValueError("At least three core-to-surface temperature nodes are required")
    if not np.all(np.isfinite(temperature)):
        raise ValueError("Initial temperatures must be finite")
    for value in temperature:
        domain.validate_temperature(MODEL_ID, float(value))
    domain.validate_temperature(MODEL_ID, ambient_temperature_k)
    domain.validate_parameter(MODEL_ID, "density_kg_m3", density_kg_m3)
    domain.validate_parameter(MODEL_ID, "specific_heat_j_kg_k", specific_heat_j_kg_k)
    domain.validate_parameter(MODEL_ID, "conductivity_w_m_k", conductivity_w_m_k)
    domain.validate_parameter(MODEL_ID, "dx_m", dx_m)
    domain.validate_parameter(MODEL_ID, "dt_s", dt_s)
    domain.validate_parameter(
        MODEL_ID, "convection_coefficient_w_m2_k", convection_coefficient_w_m2_k
    )
    domain.validate_fraction(MODEL_ID, "emissivity", emissivity)
    domain.validate_parameter(
        MODEL_ID, "volumetric_heat_generation_w_m3", volumetric_heat_generation_w_m3
    )
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 0:
        raise ValueError("steps must be a non-negative integer")

    node_count = temperature.size
    radius_or_half_thickness = dx_m * (node_count - 1)
    if geometry == "plate":
        volumes = np.full(node_count, dx_m)
        volumes[[0, -1]] *= 0.5
        face_areas = np.ones(node_count - 1)
        surface_area = 1.0
    else:
        radii = np.arange(node_count, dtype=float) * dx_m
        boundaries = np.empty(node_count + 1)
        boundaries[0] = 0.0
        boundaries[1:-1] = (radii[:-1] + radii[1:]) * 0.5
        boundaries[-1] = radius_or_half_thickness
        volumes = math.pi * (boundaries[1:] ** 2 - boundaries[:-1] ** 2)
        face_areas = 2.0 * math.pi * boundaries[1:-1]
        surface_area = 2.0 * math.pi * radius_or_half_thickness

    conductances = conductivity_w_m_k * face_areas / dx_m
    conduction_diagonal = np.zeros(node_count)
    conduction_diagonal[:-1] -= conductances
    conduction_diagonal[1:] -= conductances
    conduction = diags(
        (conductances, conduction_diagonal, conductances),
        offsets=(-1, 0, 1),
        format="csc",
    )
    capacities = density_kg_m3 * specific_heat_j_kg_k * volumes
    volumetric_source = volumetric_heat_generation_w_m3 * volumes
    def boundary_inward_flux(surface_temperature: float) -> float:
        return surface_area * (
            convection_coefficient_w_m2_k
            * (ambient_temperature_k - surface_temperature)
            + emissivity
            * STEFAN_BOLTZMANN_W_M2_K4
            * (ambient_temperature_k**4 - surface_temperature**4)
        )

    history = [temperature.tolist()]
    for _ in range(steps):
        old_temperature = temperature.copy()
        old_flux = boundary_inward_flux(float(old_temperature[-1]))
        estimate = old_temperature.copy()
        for _ in range(50):
            new_flux = boundary_inward_flux(float(estimate[-1]))
            residual = (
                capacities * (estimate - old_temperature)
                - 0.5
                * dt_s
                * (
                    conduction @ old_temperature
                    + conduction @ estimate
                    + 2.0 * volumetric_source
                )
            )
            residual[-1] -= 0.5 * dt_s * (old_flux + new_flux)
            jacobian_diagonal = capacities - 0.5 * dt_s * conduction_diagonal
            jacobian_diagonal[-1] += (
                0.5
                * dt_s
                * surface_area
                * (
                    convection_coefficient_w_m2_k
                    + 4.0
                    * emissivity
                    * STEFAN_BOLTZMANN_W_M2_K4
                    * estimate[-1] ** 3
                )
            )
            jacobian = diags(
                (
                    -0.5 * dt_s * conductances,
                    jacobian_diagonal,
                    -0.5 * dt_s * conductances,
                ),
                offsets=(-1, 0, 1),
                format="csc",
            )
            correction = np.asarray(spsolve(jacobian, -residual), dtype=float)
            estimate += correction
            if not np.all(np.isfinite(estimate)):
                raise ArithmeticError("Heat-transfer solve produced a non-finite profile")
            temperature_scale = max(1.0, float(np.max(np.abs(estimate))))
            energy_scale = max(
                1.0, float(np.max(capacities)) * temperature_scale
            )
            if (
                float(np.max(np.abs(correction))) <= 1e-10 * temperature_scale
                and float(np.max(np.abs(residual))) <= 1e-10 * energy_scale
            ):
                break
        else:
            raise ArithmeticError("Radiative boundary iteration failed to converge")
        for value in estimate:
            domain.validate_temperature(MODEL_ID, float(value))
        temperature = estimate
        history.append(temperature.tolist())

    return {
        "time_s": [index * dt_s for index in range(steps + 1)],
        "temperature_history_k": history,
        "surface_temperature_k": [profile[-1] for profile in history],
        "core_temperature_k": [profile[0] for profile in history],
    }
