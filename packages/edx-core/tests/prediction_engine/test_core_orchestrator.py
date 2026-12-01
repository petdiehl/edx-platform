"""Monte Carlo uncertainty and hybrid-calibration receipt integration."""

import numpy as np
import pytest

from edx_core.contracts.schemas import ChemicalComposition, HeatRecord
from edx_core.intelligence.hybrid_calibrator import HybridResidualCalibrator
from edx_core.prediction_engine.orchestrator import (
    CorePredictionOrchestrator,
    PredictionOrchestrator,
)
from edx_core.validation_center.guards import OutOfDomainError


def _fitted_calibrator() -> HybridResidualCalibrator:
    features = np.arange(10, dtype=float).reshape(-1, 1)
    physical = np.linspace(100.0, 190.0, 10)
    residual = np.asarray([1.0, 1.2, 0.8, 1.1, 0.9, 1.3, 0.7, 1.0, 1.1, 0.9])
    return HybridResidualCalibrator(n_splits=3, random_state=4).fit(
        features,
        physical + residual,
        physical,
        heat_ids=[f"heat-{index}" for index in range(10)],
        furnace_ids=[f"furnace-{index}" for index in range(10)],
    )


def test_core_orchestrator_propagates_input_uncertainty_with_1000_samples() -> None:
    receipt = CorePredictionOrchestrator(random_seed=12).calculate(
        "EDX-TEMP-HJ-1945",
        temperature_k=800.0,
        duration_s=7200.0,
        celsius_constant=20.0,
        input_uncertainties={"temperature_k": 2.0, "duration_s": 100.0},
    )

    assert receipt.input_snapshot["monte_carlo_samples"] == 1000
    assert receipt.uncertainty_std["hollomon_jaffe_parameter"] > 0.0
    lower, upper = receipt.confidence_interval_95["hollomon_jaffe_parameter"]
    assert lower < receipt.result_value_si["hollomon_jaffe_parameter"] < upper
    assert receipt.warnings == []


def test_core_orchestrator_rejects_bad_uncertainty_parameters() -> None:
    engine = CorePredictionOrchestrator(random_seed=2)
    with pytest.raises(ValueError, match="non-negative"):
        engine.calculate(
            "EDX-TEMP-HJ-1945",
            temperature_k=800.0,
            duration_s=7200.0,
            celsius_constant=20.0,
            input_uncertainties={"temperature_k": -1.0},
        )
    with pytest.raises(ValueError, match="Unknown uncertain input"):
        engine.calculate(
            "EDX-TEMP-HJ-1945",
            temperature_k=800.0,
            duration_s=7200.0,
            celsius_constant=20.0,
            input_uncertainties={"unknown": 1.0},
        )


def test_out_of_distribution_calibration_falls_back_and_warns_in_receipt() -> None:
    receipt = CorePredictionOrchestrator(
        calibrator=_fitted_calibrator()
    ).calculate(
        "EDX-TEMP-HJ-1945",
        temperature_k=800.0,
        duration_s=7200.0,
        celsius_constant=20.0,
        calibration_features=[1_000_000.0],
    )

    assert receipt.warnings
    assert "fallback_to_physics=True" in receipt.warnings[0]
    assert receipt.result_value_si["hollomon_jaffe_parameter"] == pytest.approx(
        16240.8239965312
    )


def test_core_orchestrator_propagates_composition_uncertainty() -> None:
    receipt = CorePredictionOrchestrator(random_seed=4).calculate(
        "EDX-CRIT-ANDREWS-1965",
        composition=ChemicalComposition(C=0.2, Mn=0.5),
        input_uncertainties={"composition.C": 0.005},
    )

    assert receipt.uncertainty_std["Ac1"] > 0.0
    assert receipt.result_unit_si["Ac1"] == "K"
    assert receipt.input_snapshot["monte_carlo_samples"] == 1000


def test_monte_carlo_rejects_samples_outside_the_registered_domain() -> None:
    with pytest.raises(OutOfDomainError):
        CorePredictionOrchestrator(random_seed=12).calculate(
            "EDX-TEMP-HJ-1945",
            temperature_k=800.0,
            duration_s=7200.0,
            celsius_constant=20.0,
            input_uncertainties={"temperature_k": 200.0},
        )


def test_heat_transfer_model_is_available_through_registry_orchestrator() -> None:
    receipt = PredictionOrchestrator().calculate(
        "EDX-HEAT-FOURIER-1D",
        initial_temperature_k=[800.0, 800.0, 800.0],
        density_kg_m3=7800.0,
        specific_heat_j_kg_k=500.0,
        conductivity_w_m_k=35.0,
        dx_m=0.01,
        dt_s=1.0,
        steps=2,
        geometry="plate",
        ambient_temperature_k=400.0,
        convection_coefficient_w_m2_k=10.0,
    )

    assert receipt.model_version == "1.0.0"
    assert receipt.result_unit_si["surface_temperature_k"] == "K"
    assert receipt.result_si["surface_temperature_k"] < 800.0


def test_heat_transfer_orchestrator_requires_all_mesh_inputs() -> None:
    with pytest.raises(ValueError, match="initial_temperature_k"):
        PredictionOrchestrator().calculate("EDX-HEAT-FOURIER-1D")


def test_configured_calibrator_requires_features_and_target() -> None:
    engine = CorePredictionOrchestrator(calibrator=_fitted_calibrator())
    with pytest.raises(ValueError, match="calibration_features"):
        engine.calculate(
            "EDX-TEMP-HJ-1945",
            temperature_k=800.0,
            duration_s=7200.0,
            celsius_constant=20.0,
        )
    with pytest.raises(ValueError, match="calibration_target"):
        engine.calculate(
            "EDX-CRIT-ANDREWS-1965",
            composition=ChemicalComposition(C=0.2, Mn=0.5),
            calibration_features=[2.0],
        )
    with pytest.raises(ValueError, match="Unknown calibration target"):
        engine.calculate(
            "EDX-TEMP-HJ-1945",
            temperature_k=800.0,
            duration_s=7200.0,
            celsius_constant=20.0,
            calibration_features=[2.0],
            calibration_target="unknown",
        )


def test_input_sampling_validates_uncertainty_paths_and_vector_sampling() -> None:
    engine = CorePredictionOrchestrator(random_seed=3)
    with pytest.raises(ValueError, match="continuous numeric"):
        engine._sample_inputs({"temperature_k": True}, {"temperature_k": 1.0})
    with pytest.raises(ValueError, match="Unsupported uncertain input"):
        engine._sample_inputs({"temperature_k": 800.0}, {"unknown.field": 1.0})
    with pytest.raises(ValueError, match="Unknown composition element"):
        engine._sample_inputs(
            {"composition": ChemicalComposition(C=0.2)},
            {"composition.Xx": 0.1},
        )

    sampled = engine._sample_inputs(
        {"initial_temperature_k": [800.0, 790.0]},
        {"initial_temperature_k": 1.0},
    )
    assert len(sampled["initial_temperature_k"]) == 2
    assert sampled["initial_temperature_k"][0] - 800.0 == pytest.approx(
        sampled["initial_temperature_k"][1] - 790.0
    )


def test_critical_temperature_runner_accepts_example_heat_without_microstructure() -> None:
    composition = ChemicalComposition(
        C=0.42, Mn=0.75, Si=0.25, Cr=1.05, Mo=0.20
    )
    heat = HeatRecord(
        tenant_id="edx_pilot",
        heat_id="CORRIDA-001",
        steel_grade="AISI 4140",
        composition=composition,
        austenitizing_temp_K=1123.15,
        grain_size_astm=8.0,
        source_doc="Certificado Usina",
    )

    receipt = CorePredictionOrchestrator().run_critical_temperatures(heat)

    assert receipt.result_si["Ac1"] > 0.0
    assert receipt.result_si["Ac3"] > 0.0
    assert receipt.result_si["Ms"] > 0.0
    assert receipt.input_snapshot["heat_record"]["heat_id"] == "CORRIDA-001"
    assert receipt.input_snapshot["heat_record"]["initial_microstructure"] is None
    assert any(
        "collapse to deterministic point estimates" in item
        for item in receipt.assumptions
    )
    assert not any("±0.1%" in item for item in receipt.assumptions)


def test_critical_temperature_runner_requires_composition() -> None:
    heat = HeatRecord(
        tenant_id="edx_pilot",
        heat_id="CORRIDA-002",
        steel_grade="AISI 4140",
        austenitizing_temp_K=1123.15,
        grain_size_astm=8.0,
        source_doc="Certificado Usina",
    )
    with pytest.raises(ValueError, match="composition"):
        CorePredictionOrchestrator().run_critical_temperatures(heat)
