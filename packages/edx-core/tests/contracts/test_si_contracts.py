"""SI contracts and immutable provenance records."""

import math
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from edx_core.contracts.schemas import (
    CalculationReceipt,
    ChemicalComposition,
    HeatRecord,
    ThermalState,
)


def test_composition_converts_weight_percent_to_mass_fraction() -> None:
    composition = ChemicalComposition(C=0.2, Mn=0.5)

    fractions = composition.to_mass_fraction()

    assert fractions["C"] == pytest.approx(0.002)
    assert fractions["Mn"] == pytest.approx(0.005)
    assert sum(fractions.values()) == pytest.approx(0.007)
    with pytest.raises(ValidationError):
        composition.C = 0.3


def test_thermal_state_uses_kelvin_and_seconds() -> None:
    state = ThermalState.from_celsius(T_C=100.0, t_hours=2.0)

    assert state.T_K == pytest.approx(373.15)
    assert state.t_s == pytest.approx(7200.0)
    with pytest.raises(ValidationError):
        ThermalState(T_K=0.0, t_s=0.0)
    with pytest.raises(ValidationError):
        ThermalState(T_K=300.0, t_s=-1.0)
    with pytest.raises(ValidationError):
        ThermalState(T_K="373.15 kelvin", t_s=0.0)
    with pytest.raises(ValueError):
        ThermalState.from_celsius(T_C=math.inf, t_hours=1.0)


def test_heat_record_requires_complete_current_metallurgical_contract() -> None:
    record = HeatRecord(
        tenant_id="tenant-1",
        heat_id="heat-1",
        steel_grade="42CrMo4",
        initial_microstructure="austenite",
        austenitizing_temp_K=1123.15,
        grain_size_astm=8.0,
        source_doc="lab-record-1",
    )

    assert record.steel_grade == "42CrMo4"
    with pytest.raises(ValidationError):
        HeatRecord(
            tenant_id="tenant-1",
            heat_id="heat-2",
            steel_grade="42CrMo4",
        )


def test_calculation_receipt_normalizes_utc_and_is_immutable() -> None:
    receipt = CalculationReceipt(
        timestamp_utc=datetime(2026, 1, 1, tzinfo=timezone.utc),
        model_id="model-1",
        model_version="1",
        reference_doi="10.1234/example",
        input_snapshot={"temperature_k": 900.0},
        assumptions=[],
        result_value_si=1.0,
        result_unit_si="K",
        uncertainty_std=0.01,
        confidence_interval_95=(0.98, 1.02),
        domain_status="in_domain",
        warnings=[],
    )

    assert receipt.timestamp_utc.utcoffset().total_seconds() == 0
    with pytest.raises(ValidationError):
        receipt.model_id = "changed"
