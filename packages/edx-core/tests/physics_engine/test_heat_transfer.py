"""Conservation, boundary, and stability checks for Fourier heat transfer."""

import math

import numpy as np
import pytest

from edx_core.physics_engine import heat_transfer
from edx_core.physics_engine.heat_transfer import solve_heat_transfer_1d
from edx_core.validation_center.guards import DomainValidator, OutOfDomainError


@pytest.mark.parametrize("geometry", ["plate", "cylinder"])
def test_adiabatic_solver_conserves_energy_with_uniform_heat_source(
    geometry: str,
) -> None:
    """Finite-volume control volumes conserve input energy in both geometries."""
    dx = 0.01
    initial = [900.0, 850.0, 800.0, 750.0]
    source = 2.0e6
    density = 7800.0
    specific_heat = 500.0
    result = solve_heat_transfer_1d(
        initial,
        density,
        specific_heat,
        35.0,
        dx,
        0.2,
        4,
        geometry=geometry,
        volumetric_heat_generation_w_m3=source,
    )
    if geometry == "plate":
        weights = [dx / 2.0, dx, dx, dx / 2.0]
        total_volume = dx * (len(initial) - 1)
    else:
        outer_radius = dx * (len(initial) - 1)
        boundaries = [0.0, dx / 2.0, 1.5 * dx, 2.5 * dx, outer_radius]
        weights = [
            math.pi * (outer**2 - inner**2)
            for inner, outer in zip(boundaries[:-1], boundaries[1:])
        ]
        total_volume = math.pi * outer_radius**2

    before = density * specific_heat * math.fsum(
        weight * value for weight, value in zip(weights, initial)
    )
    final = result["temperature_history_k"][-1]
    after = density * specific_heat * math.fsum(
        weight * value for weight, value in zip(weights, final)
    )
    expected_energy = source * total_volume * 0.2 * 4

    assert after - before == pytest.approx(expected_energy, rel=1e-10)
    assert result["core_temperature_k"][0] == initial[0]
    assert result["surface_temperature_k"][-1] == final[-1]


def test_convection_and_radiation_cool_surface_and_core() -> None:
    result = solve_heat_transfer_1d(
        [1000.0] * 8,
        7800.0,
        500.0,
        35.0,
        0.005,
        2.0,
        10,
        geometry="cylinder",
        convection_coefficient_w_m2_k=100.0,
        ambient_temperature_k=300.0,
        emissivity=0.8,
    )

    assert result["surface_temperature_k"][-1] < result["surface_temperature_k"][0]
    assert result["core_temperature_k"][-1] < result["core_temperature_k"][0]
    assert all(temperature > 0.0 for temperature in result["surface_temperature_k"])


def test_cn_solver_remains_stable_for_large_time_step() -> None:
    result = solve_heat_transfer_1d(
        [1000.0] * 5,
        7800.0,
        500.0,
        35.0,
        0.001,
        10.0,
        1,
        geometry="plate",
        convection_coefficient_w_m2_k=100.0,
        ambient_temperature_k=300.0,
    )

    assert all(300.0 <= value <= 1000.0 for value in result["temperature_history_k"][-1])


@pytest.mark.parametrize(
    "overrides",
    [
        {"geometry": "sphere"},
        {"density_kg_m3": 0.0},
        {"emissivity": 1.1},
        {"ambient_temperature_k": 3600.0},
        {"steps": -1},
    ],
)
def test_heat_solver_rejects_invalid_or_unregistered_domain(overrides: dict) -> None:
    params = {
        "initial_temperature_k": [800.0, 800.0, 800.0],
        "density_kg_m3": 7800.0,
        "specific_heat_j_kg_k": 500.0,
        "conductivity_w_m_k": 35.0,
        "dx_m": 0.01,
        "dt_s": 1.0,
        "steps": 1,
        "geometry": "plate",
    }
    params.update(overrides)
    expected_error = ValueError if overrides.get("steps") == -1 or overrides.get("geometry") == "sphere" else OutOfDomainError
    with pytest.raises(expected_error):
        solve_heat_transfer_1d(**params)


def test_heat_solver_uses_supplied_domain_validator() -> None:
    validator = DomainValidator()
    validator.registry["models"]["EDX-HEAT-FOURIER-1D"]["valid_domain"][
        "temperature_k"
    ] = [500.0, 600.0]
    with pytest.raises(OutOfDomainError):
        solve_heat_transfer_1d(
            [800.0, 800.0, 800.0],
            7800.0,
            500.0,
            35.0,
            0.01,
            1.0,
            1,
            geometry="plate",
            validator=validator,
        )


@pytest.mark.parametrize("initial", [[800.0, 800.0], [800.0, math.nan, 800.0]])
def test_heat_solver_rejects_bad_temperature_profiles(initial: list[float]) -> None:
    with pytest.raises(ValueError):
        solve_heat_transfer_1d(
            initial,
            7800.0,
            500.0,
            35.0,
            0.01,
            1.0,
            1,
            geometry="plate",
        )


def test_heat_solver_reports_non_finite_linear_solution(monkeypatch) -> None:
    monkeypatch.setattr(
        heat_transfer,
        "spsolve",
        lambda _matrix, right_hand_side: np.full_like(right_hand_side, math.nan),
    )
    with pytest.raises(ArithmeticError, match="non-finite"):
        solve_heat_transfer_1d(
            [800.0, 800.0, 800.0],
            7800.0,
            500.0,
            35.0,
            0.01,
            1.0,
            1,
            geometry="plate",
            ambient_temperature_k=400.0,
            convection_coefficient_w_m2_k=10.0,
        )


def test_heat_solver_reports_radiation_iteration_non_convergence(monkeypatch) -> None:
    monkeypatch.setattr(
        heat_transfer,
        "spsolve",
        lambda _matrix, right_hand_side: np.zeros_like(right_hand_side),
    )
    with pytest.raises(ArithmeticError, match="failed to converge"):
        solve_heat_transfer_1d(
            [800.0, 800.0, 800.0],
            7800.0,
            500.0,
            35.0,
            0.01,
            1.0,
            1,
            geometry="plate",
            ambient_temperature_k=400.0,
            convection_coefficient_w_m2_k=10.0,
        )
