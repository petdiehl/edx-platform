"""Dimensional and physical invariants for the EDX core."""

import math

import pint
import pytest
from hypothesis import given, strategies as st

from edx_core.contracts.schemas import (
    ChemicalComposition,
    HeatRecord,
    ThermalCondition,
)
from edx_core.physics_engine.diffusion import (
    arrhenius_diffusivity_m2_s,
    solve_fick_1d,
)
from edx_core.physics_engine.martensite import martensite_fraction
from edx_core.physics_engine.tempering import hollomon_jaffe_parameter
from edx_core.materials_db.repository import (
    InMemoryHeatRepository,
    JsonHeatRepository,
)
from edx_core.prediction_engine.orchestrator import PredictionOrchestrator
from edx_core.validation_center.guards import (
    DomainValidator,
    OutOfDomainError,
)

ureg = pint.UnitRegistry()


@given(
    available=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
    delta_k=st.floats(min_value=0.001, max_value=1000.0, allow_nan=False),
)
def test_martensite_fraction_is_bounded(available: float, delta_k: float) -> None:
    """The Koistinen-Marburger result remains between zero and available austenite."""
    fraction = martensite_fraction(
        500.0, 500.0 + delta_k, available, DomainValidator()
    )
    assert 0.0 <= fraction <= available <= 1.0


@given(
    temperature=st.floats(min_value=700.0, max_value=972.0, allow_nan=False),
    duration=st.floats(min_value=1.0, max_value=1.0e7, allow_nan=False),
)
def test_hollomon_jaffe_parameter_increases_with_temperature_and_time(
    temperature: float, duration: float
) -> None:
    """P increases with temperature and time for a positive temperature and C."""
    baseline = hollomon_jaffe_parameter(temperature, duration, 20.0)
    assert hollomon_jaffe_parameter(temperature + 1.0, duration, 20.0) > baseline
    assert hollomon_jaffe_parameter(temperature, duration * 2.0, 20.0) > baseline


@given(
    temperature=st.floats(min_value=700.0, max_value=1400.0, allow_nan=False),
    activation_energy=st.floats(min_value=1.0, max_value=300000.0, allow_nan=False),
)
def test_arrhenius_diffusivity_has_dimensions_and_increases_with_temperature(
    temperature: float, activation_energy: float
) -> None:
    """D is expressed in m²/s and is monotonic in temperature for positive Q."""
    validator = DomainValidator()
    diffusivity = arrhenius_diffusivity_m2_s(
        temperature, 1.0e-4, activation_energy, validator
    )
    higher = arrhenius_diffusivity_m2_s(
        temperature + 0.1, 1.0e-4, activation_energy, validator
    )
    assert (diffusivity * ureg.meter**2 / ureg.second).check(
        "[length] ** 2 / [time]"
    )
    assert 0.0 <= diffusivity <= 1.0e-4
    assert higher >= diffusivity


def test_si_input_conversion_and_positive_kelvin() -> None:
    """Thermal input quantities are converted to SI and absolute zero is rejected."""
    condition = ThermalCondition(
        temperature_k="100 degC",
        duration_s="2 hour",
        pressure_pa="1 bar",
    )
    assert condition.temperature_k == pytest.approx(373.15)
    assert condition.duration_s == pytest.approx(7200.0)
    assert condition.pressure_pa == pytest.approx(100000.0)
    with pytest.raises(ValueError):
        ThermalCondition(temperature_k="-1 kelvin")
    with pytest.raises(ValueError):
        ThermalCondition(temperature_k="5 meter")


def test_composition_total_and_solver_invariants() -> None:
    """Composition cannot exceed 100 wt.% and diffusion preserves constants."""
    with pytest.raises(ValueError):
        ChemicalComposition(C=60.0, Mn=41.0)
    constant = solve_fick_1d([1.0, 1.0, 1.0, 1.0], 1.0e-9, 1.0e-3, 0.1, 3)
    assert constant == pytest.approx([1.0] * 4)
    implicit = solve_fick_1d([1.0, 0.0, 0.0, 0.0], 1.0e-9, 1.0e-3, 0.1, 1, "implicit")
    assert all(value >= 0.0 for value in implicit)
    assert math.fsum([implicit[0] / 2.0, *implicit[1:-1], implicit[-1] / 2.0]) == pytest.approx(
        0.5
    )
    assert solve_fick_1d([0.0, 1.0, 0.0], 0.0, 1.0, 1.0, 1) == [0.0, 1.0, 0.0]
    assert solve_fick_1d([0.0, 1.0, 0.0], 1.0, 1.0, 1.0, 0) == [0.0, 1.0, 0.0]
    with pytest.raises(ValueError):
        solve_fick_1d([0.0, 1.0, 0.0], 1.0, 1.0, 1.0, 1)


def _heat_record(tenant_id: str = "tenant-a", heat_id: str = "heat-1") -> HeatRecord:
    """Build a traceable heat fixture for repository contract tests."""
    return HeatRecord(
        heat_id=heat_id,
        furnace_id="furnace-1",
        tenant_id=tenant_id,
        composition=ChemicalComposition(C=0.2),
        thermal_condition=ThermalCondition(temperature_k=1000.0),
        source="lab notebook",
        experimental_properties={"hardness_hv": 220.0},
    )


def test_repositories_enforce_tenant_scoped_heat_storage(tmp_path) -> None:
    """Memory and JSON stores preserve provenance and tenant-specific identity."""
    memory = InMemoryHeatRepository()
    record = _heat_record()
    memory.save(record)
    assert memory.get("tenant-a", "heat-1") == record
    memory.save(_heat_record(tenant_id="tenant-b"))
    assert memory.get("tenant-b", "heat-1").tenant_id == "tenant-b"
    with pytest.raises(KeyError):
        memory.get("tenant-c", "heat-1")

    path = tmp_path / "nested" / "heats.json"
    repository = JsonHeatRepository(path)
    assert repository._read() == []
    repository.save(record)
    assert repository.get("tenant-a", "heat-1") == record
    repository.save(_heat_record(tenant_id="tenant-a", heat_id="heat-1"))
    repository.save(_heat_record(tenant_id="tenant-b", heat_id="heat-1"))
    assert len(repository._read()) == 2
    with pytest.raises(KeyError):
        repository.get("tenant-c", "heat-1")


def test_json_repository_rejects_malformed_document(tmp_path) -> None:
    """Malformed persisted JSON or a non-list root is reported explicitly."""
    path = tmp_path / "heats.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON list"):
        JsonHeatRepository(path)._read()
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        JsonHeatRepository(path)._read()


def test_orchestrator_returns_receipts_for_all_registered_models() -> None:
    """Every registered calculation includes its reference, inputs, and interval."""
    engine = PredictionOrchestrator()
    composition = ChemicalComposition(C=0.2, Mn=0.5, Si=0.25, Cr=0.1)
    receipts = [
        engine.calculate("EDX-CRIT-ANDREWS-1965", composition=composition),
        engine.calculate(
            "EDX-MART-KM-1959",
            temperature_k=400.0,
            martensite_start_k=500.0,
            available_austenite_fraction=0.8,
        ),
        engine.calculate(
            "EDX-TEMP-HJ-1945",
            temperature_k=800.0,
            duration_s=7200.0,
            celsius_constant=20.0,
        ),
        engine.calculate(
            "EDX-DIFF-FICK-1975",
            temperature_k=1000.0,
            pre_exponential_m2_s=1.0e-4,
            activation_energy_j_mol=100000.0,
        ),
    ]
    assert all(receipt.reference and receipt.model_version for receipt in receipts)
    assert all(receipt.input_snapshot and receipt.result_si for receipt in receipts)
    assert all(receipt.uncertainty_interval for receipt in receipts)
    assert all(receipt.receipt_id for receipt in receipts)
    assert all(
        receipt.timestamp_utc.utcoffset().total_seconds() == 0
        for receipt in receipts
    )
    assert receipts[0].result_unit_si == {"Ac1": "K", "Ac3": "K", "Ms": "K"}
    assert receipts[0].result_si["Ac1"] > 0.0
    assert receipts[1].result_si["martensite_fraction"] <= 0.8
    assert receipts[3].result_si["diffusivity_m2_s"] > 0.0


@pytest.mark.parametrize(
    ("model_id", "inputs"),
    [
        ("EDX-CRIT-ANDREWS-1965", {}),
        ("EDX-MART-KM-1959", {"temperature_k": 400.0}),
        (
            "EDX-MART-KM-1959",
            {"temperature_k": 400.0, "martensite_start_k": 500.0},
        ),
        ("EDX-TEMP-HJ-1945", {"temperature_k": 800.0, "duration_s": 1.0}),
        (
            "EDX-DIFF-FICK-1975",
            {"temperature_k": 1000.0, "pre_exponential_m2_s": 1.0e-4},
        ),
    ],
)
def test_orchestrator_requires_model_inputs(model_id: str, inputs: dict) -> None:
    """Missing required model parameters fail explicitly rather than defaulting."""
    with pytest.raises(ValueError):
        PredictionOrchestrator().calculate(model_id, **inputs)


def test_orchestrator_rejects_unimplemented_and_unknown_models() -> None:
    """Registry selection rejects missing implementations and unknown model IDs."""
    engine = PredictionOrchestrator()
    engine.validator.registry["models"]["UNIMPLEMENTED"] = {
        "version": "1",
        "valid_domain": {},
    }
    with pytest.raises(ValueError, match="No calculation implementation"):
        engine.calculate("UNIMPLEMENTED")
    with pytest.raises(OutOfDomainError, match="not registered"):
        engine.calculate("UNKNOWN")


@pytest.mark.parametrize(
    "values",
    [
        {"temperature_k": "not a quantity"},
        {"temperature_k": [300.0]},
    ],
)
def test_thermal_schema_rejects_invalid_quantity_types(values: dict) -> None:
    """Malformed and non-scalar dimensional input is rejected explicitly."""
    with pytest.raises(ValueError):
        ThermalCondition(**values)

    with pytest.raises(ValueError, match="scalar"):
        ThermalCondition(
            temperature_k=ureg.Quantity([300.0, 301.0], "kelvin")
        )


def test_heat_record_requires_complete_provenance_and_strict_fields() -> None:
    """Heat records require tenant, furnace, source, and reject unknown metadata."""
    record = _heat_record()
    assert record.tenant_id == "tenant-a"
    with pytest.raises(ValueError):
        HeatRecord.model_validate({**record.model_dump(), "unrecognized": "value"})


@pytest.mark.parametrize(
    "args",
    [
        (0.0, 2.0, 0.5),
        (math.nan, 600.0, 0.5),
        (500.0, 500.0, 0.5),
        (500.0, 600.0, 1.1),
    ],
)
def test_martensite_rejects_invalid_domain(args: tuple[float, float, float]) -> None:
    """Non-positive temperature, T >= Ms, and unavailable fractions outside bounds fail."""
    with pytest.raises((ValueError, OutOfDomainError)):
        martensite_fraction(*args, DomainValidator())


@pytest.mark.parametrize(
    "args",
    [
        (0.0, 1.0, 20.0),
        (800.0, 0.0, 20.0),
        (800.0, 1.0, math.nan),
    ],
)
def test_hollomon_jaffe_rejects_invalid_inputs(args: tuple[float, float, float]) -> None:
    """HJ rejects non-positive absolute temperature/time and non-finite C."""
    with pytest.raises(ValueError):
        hollomon_jaffe_parameter(*args)


@pytest.mark.parametrize(
    "args",
    [
        (1000.0, -1.0, 100000.0),
        (1000.0, 1.0e-4, -1.0),
        (1000.0, math.inf, 100000.0),
    ],
)
def test_arrhenius_rejects_invalid_material_parameters(
    args: tuple[float, float, float],
) -> None:
    """Pre-exponential diffusivity and activation energy must be finite and nonnegative."""
    with pytest.raises(ValueError):
        arrhenius_diffusivity_m2_s(*args, DomainValidator())


@pytest.mark.parametrize(
    ("concentration", "diffusivity", "dx", "dt", "steps", "method"),
    [
        ([1.0, 0.0], 1.0, 1.0, 0.1, 1, "explicit"),
        ([1.0, math.nan, 0.0], 1.0, 1.0, 0.1, 1, "explicit"),
        ([1.0, 0.0, 0.0], -1.0, 1.0, 0.1, 1, "explicit"),
        ([1.0, 0.0, 0.0], 1.0, 0.0, 0.1, 1, "explicit"),
        ([1.0, 0.0, 0.0], 1.0, 1.0, 0.0, 1, "explicit"),
        ([1.0, 0.0, 0.0], 1.0, 1.0, 0.1, -1, "explicit"),
        ([1.0, 0.0, 0.0], 1.0, 1.0, 0.1, True, "explicit"),
        ([1.0, 0.0, 0.0], 1.0, 1.0, 0.1, 1, "unknown"),
    ],
)
def test_fick_solver_rejects_invalid_grids_and_parameters(
    concentration, diffusivity, dx, dt, steps, method
) -> None:
    """The numerical solver reports invalid domain, grid, stability, and method input."""
    with pytest.raises(ValueError):
        solve_fick_1d(concentration, diffusivity, dx, dt, steps, method)


def test_explicit_solver_advances_a_nonuniform_profile() -> None:
    """The explicit finite-difference method smooths a profile without instability."""
    result = solve_fick_1d([0.0, 1.0, 0.0], 1.0, 1.0, 0.1, 1)
    assert result == pytest.approx([0.2, 0.8, 0.2])


def test_pint_quantity_object_is_converted_to_si() -> None:
    """Pint quantity objects are converted with dimension checking."""
    condition = ThermalCondition(temperature_k=ureg.Quantity(25.0, "degC"))
    assert condition.temperature_k == pytest.approx(298.15)
